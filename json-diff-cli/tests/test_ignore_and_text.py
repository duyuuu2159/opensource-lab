import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from json_diff_cli import diff_json
from json_diff_cli.__main__ import main


class IgnorePathTests(unittest.TestCase):
    def test_missing_and_null_are_both_filterable(self):
        old = {"gone": None, "a": [1], "keep": None}
        new = {"new": None, "a": [1, 2]}
        ignored = ["/new", "/gone", "/a/1"]
        for left, right, kind in ((old, new, "removed"), (new, old, "added")):
            with self.subTest(kind=kind):
                result = diff_json(left, right, ignore_paths=iter(ignored))
                self.assertEqual(result, [
                    {"path": "/keep", "change": kind, "left": None, "right": None}
                ])

    def test_no_prefix_globs_or_reindexing(self):
        old = {"meta": {"ts": 1}, "metadata": 1, "a": [10, 20], "*": 0}
        new = {"meta": None, "metadata": 2, "a": [11, 21], "*": 1}
        changes = diff_json(old, new, ignore_paths=("/meta", "/meta", "/a/0", "/*"))
        self.assertEqual([x["path"] for x in changes], ["/a/1", "/metadata"])
        self.assertEqual(changes[0]["left"], 20)

    def test_root_is_not_the_empty_key(self):
        self.assertEqual(diff_json(True, 1, ignore_paths=[""]), [])
        self.assertEqual(diff_json({"": 0}, {"": 1}, ignore_paths=["/"]), [])
        self.assertEqual(diff_json([], {}, ignore_paths=["/"])[0]["path"], "")

    def test_new_parent_is_a_single_change(self):
        value = {"meta": {"time": 1}}
        self.assertEqual(diff_json({}, value, ignore_paths=["/meta/time"])[0]["path"], "/meta")
        self.assertEqual(diff_json({}, value, ignore_paths=["/meta"]), [])

    def test_escaped_tokens_and_empty_segments_are_literal(self):
        old = {"~1": 1, "/": 1, "": {"状态": 1}, "~": 1}
        self.assertEqual(diff_json(old, {}, ignore_paths=["/~01", "/~1", "//状态", "/~0"])[0]["path"], "/")
        self.assertEqual(diff_json(old, {**old, "": {"状态": 2}}, ignore_paths=["//状态"]), [])

    def test_validate_all_pointers_even_if_root_skipped(self):
        for bad in ("/~02/~x", "/~00~", "#/path", " /path"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                diff_json(None, None, ignore_paths=["", bad])
        for bad in ("/abc", b"/path", [None], [1]):
            with self.subTest(bad=bad), self.assertRaises(TypeError):
                diff_json({}, {}, ignore_paths=bad)

    def test_numeric_comparison_and_booleans(self):
        self.assertEqual(diff_json([1, 0.0], [1.0, 0]), [])
        self.assertEqual([c["path"] for c in diff_json([False, True], [0, 1.0])], ["/0", "/1"])


class CliTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.left = Path(temp.name) / "旧.json"
        self.right = Path(temp.name) / "新.json"
        self.left.write_text('{"分数":1,"旧":null}', encoding="utf-8-sig")
        self.right.write_text('{"分数":2,"新":null}', encoding="utf-8")

    def invoke(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            status = main([str(self.left), str(self.right), *args])
        return status, out.getvalue(), err.getvalue()

    def test_default_is_machine_readable_and_does_not_modify_inputs(self):
        inputs = [p.read_bytes() for p in (self.left, self.right)]
        status, out, err = self.invoke()
        self.assertEqual((status, err), (1, ""))
        self.assertEqual([c["change"] for c in json.loads(out)], ["changed", "added", "removed"])
        self.assertTrue(out.isascii())
        self.assertEqual(inputs, [p.read_bytes() for p in (self.left, self.right)])

    def test_text_identifies_added_and_removed_nulls(self):
        status, out, err = self.invoke("--format", "text")
        self.assertEqual((status, err), (1, ""))
        self.assertEqual(out.splitlines(), ['修改 "/分数"：1 → 2', '新增 "/新"：null', '删除 "/旧"：null'])
        self.assertEqual(self.invoke("--format", "text", "--ignore-path="), (0, "未发现差异\n", ""))
        self.assertEqual(self.invoke("--ignore-path="), (0, "[]\n", ""))

    def test_text_root_and_control_characters(self):
        self.left.write_text("null", encoding="utf-8")
        self.right.write_text('"字\\n幕"', encoding="utf-8")
        self.assertEqual(self.invoke("--format", "text"), (1, '修改 根值：null → "字\\n幕"\n', ""))
        self.left.write_text("{}", encoding="utf-8")
        self.right.write_text('{"x\\ny":1}', encoding="utf-8")
        self.assertEqual(self.invoke("--format", "text")[1], '新增 "/x\\ny"：1\n')

    def test_gbk_pipe_escapes_only_unsupported_characters(self):
        self.right.write_text('{"分数":"🌿"}', encoding="utf-8")
        with io.BytesIO() as raw, io.TextIOWrapper(raw, encoding="gbk") as stream:
            with contextlib.redirect_stdout(stream):
                status = main([str(self.left), str(self.right), "--format", "text"])
            stream.flush()
            text = raw.getvalue().decode("gbk")
        self.assertEqual(status, 1)
        self.assertIn("分数", text)
        self.assertIn(r"\U0001f33f", text)

    def test_invalid_input_includes_file_and_location_even_if_ignored(self):
        self.right.write_bytes(b'{\n"key":}')
        status, out, err = self.invoke("--ignore-path=")
        self.assertEqual((status, out), (2, ""))
        self.assertIn("新.json", err)
        self.assertIn("第 2 行，第 7 列", err)

    def test_invalid_encoding_and_nonfinite_numbers(self):
        for data in (b"\xff", b"NaN", b"Infinity", b"-Infinity", b"1e500"):
            with self.subTest(data=data):
                self.right.write_bytes(data)
                status, out, err = self.invoke()
                self.assertEqual((status, out), (2, ""))
                self.assertIn("新.json", err)
                self.assertNotIn("Traceback", err)

    def test_missing_file_is_an_input_error(self):
        self.right.unlink()
        status, out, err = self.invoke()
        self.assertEqual((status, out), (2, ""))
        self.assertIn("无法读取", err)
        self.assertIn("新.json", err)
