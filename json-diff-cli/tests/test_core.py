import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from json_diff_cli.core import diff_json
from json_diff_cli.__main__ import main


class DiffJsonTests(unittest.TestCase):
    def test_nested_changes_and_array_indexes(self):
        changes = diff_json({"a": {"x": 1}, "items": [1, 2]}, {"a": {"x": 3}, "items": [1, 4, 5]})
        self.assertEqual([item["path"] for item in changes], ["/a/x", "/items/1", "/items/2"])
        self.assertEqual(changes[0]["change"], "changed")
        self.assertEqual(changes[-1]["change"], "added")

    def test_pointer_escape_and_null_presence(self):
        changes = diff_json({}, {"a/b~c": None})
        self.assertEqual(changes, [{"path": "/a~1b~0c", "change": "added", "left": None, "right": None}])
        removed = diff_json({"gone": None}, {})[0]
        self.assertEqual(removed["change"], "removed")

    def test_identical_and_type_distinction(self):
        self.assertEqual(diff_json({"x": True}, {"x": True}), [])
        self.assertEqual(diff_json({"x": True}, {"x": 1})[0]["change"], "changed")

    def test_ignore_exact_pointer_and_escaped_tokens(self):
        left = {"meta": {"generatedAt": "old", "keep": 1}, "a/b~c": 1}
        right = {"meta": {"generatedAt": "new", "keep": 2}, "a/b~c": 2}
        changes = diff_json(
            left,
            right,
            ignore_paths=("/meta/generatedAt", "/a~1b~0c"),
        )
        self.assertEqual([item["path"] for item in changes], ["/meta/keep"])

    def test_ignore_container_pointer_suppresses_its_reported_change(self):
        changes = diff_json(
            {"meta": {"a": 1}, "stable": 1},
            {"meta": {"a": 2}, "stable": 2},
            ignore_paths=("/meta",),
        )
        self.assertEqual([item["path"] for item in changes], ["/stable"])

    def test_invalid_ignore_pointer_is_rejected(self):
        for pointer in ("meta/value", "/meta/~2value", "/meta/~"):
            with self.subTest(pointer=pointer), self.assertRaises(ValueError):
                diff_json({}, {}, ignore_paths=(pointer,))

    def test_cli_exit_codes(self):
        with tempfile.TemporaryDirectory() as temp:
            left = Path(temp) / "left.json"
            right = Path(temp) / "right.json"
            left.write_text(json.dumps({"n": 1}), encoding="utf-8")
            right.write_text(json.dumps({"n": 1}), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main([str(left), str(right)]), 0)
                right.write_text(json.dumps({"n": 2}), encoding="utf-8")
                self.assertEqual(main([str(left), str(right)]), 1)

    def test_cli_repeatable_ignore_path_keeps_other_differences(self):
        with tempfile.TemporaryDirectory() as temp:
            left = Path(temp) / "left.json"
            right = Path(temp) / "right.json"
            left.write_text(
                json.dumps({"meta": {"generatedAt": "old", "count": 1}, "id": 3}),
                encoding="utf-8",
            )
            right.write_text(
                json.dumps({"meta": {"generatedAt": "new", "count": 2}, "id": 4}),
                encoding="utf-8",
            )
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                status = main([
                    str(left), str(right),
                    "--ignore-path", "/meta/generatedAt",
                    "--ignore-path", "/id",
                ])
            self.assertEqual(status, 1)
            result = json.loads(out.getvalue())
            self.assertEqual([item["path"] for item in result], ["/meta/count"])

    def test_cli_invalid_ignore_path_is_an_input_error(self):
        with tempfile.TemporaryDirectory() as temp:
            left = Path(temp) / "left.json"
            right = Path(temp) / "right.json"
            left.write_text("{}", encoding="utf-8")
            right.write_text("{}", encoding="utf-8")
            error = io.StringIO()
            with contextlib.redirect_stderr(error), self.assertRaises(SystemExit) as caught:
                main([str(left), str(right), "--ignore-path", "meta/value"])
            self.assertEqual(caught.exception.code, 2)
            self.assertIn("JSON Pointer 必须为空或以 / 开头", error.getvalue())


if __name__ == "__main__":
    unittest.main()
