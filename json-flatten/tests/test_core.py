import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from json_flatten import dumps_lines, flatten, loads_json
from json_flatten.__main__ import main


class FlattenTests(unittest.TestCase):
    def test_nested_object_keys_are_sorted(self):
        self.assertEqual(flatten({"z": 1, "a": {"y": 2, "b": 3}}), [
            {"path": "/a/b", "value": 3},
            {"path": "/a/y", "value": 2},
            {"path": "/z", "value": 1},
        ])

    def test_json_pointer_escapes_tilde_before_slash(self):
        self.assertEqual(flatten({"a~/b": 1}), [{"path": "/a~0~1b", "value": 1}])

    def test_arrays_use_zero_based_indexes(self):
        self.assertEqual(flatten(["x", {"k": 2}]), [
            {"path": "/0", "value": "x"},
            {"path": "/1/k", "value": 2},
        ])

    def test_root_scalar_has_empty_pointer(self):
        self.assertEqual(flatten(42), [{"path": "", "value": 42}])
        self.assertEqual(flatten(None), [{"path": "", "value": None}])

    def test_empty_root_object_is_preserved_as_leaf(self):
        self.assertEqual(flatten({}), [{"path": "", "value": {}}])

    def test_empty_nested_array_is_preserved_as_leaf(self):
        self.assertEqual(flatten({"items": []}), [{"path": "/items", "value": []}])

    def test_empty_object_key_uses_empty_pointer_token(self):
        self.assertEqual(flatten({"": True}), [{"path": "/", "value": True}])

    def test_unicode_is_kept_in_jsonl(self):
        output = dumps_lines({"城市": "台北"})
        self.assertIn("台北", output)
        self.assertNotIn("\\u53f0", output)
        self.assertEqual(json.loads(output)["path"], "/城市")

    def test_jsonl_records_have_stable_compact_shape(self):
        self.assertEqual(dumps_lines({"b": 2, "a": 1}),
                         '{"path":"/a","value":1}\n{"path":"/b","value":2}\n')

    def test_duplicate_object_keys_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "duplicate object key"):
            loads_json('{"a":1,"a":2}')

    def test_nested_duplicate_object_keys_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "duplicate object key"):
            loads_json('{"outer":{"x":1,"x":2}}')

    def test_non_standard_nan_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "non-standard JSON constant"):
            loads_json("NaN")

    def test_cli_stdin_outputs_jsonl(self):
        stdout = io.StringIO()
        with patch("sys.stdin", io.StringIO('{"b":2,"a":1}')), contextlib.redirect_stdout(stdout):
            self.assertEqual(main(["-"]), 0)
        self.assertEqual(stdout.getvalue(), '{"path":"/a","value":1}\n{"path":"/b","value":2}\n')

    def test_cli_file_accepts_utf8_bom_and_does_not_modify_source(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "input.json"
            original = b"\xef\xbb\xbf{\"name\": \"Mira\"}"
            source.write_bytes(original)
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                self.assertEqual(main([str(source)]), 0)
            self.assertEqual(source.read_bytes(), original)
            self.assertEqual(json.loads(stdout.getvalue()), {"path": "/name", "value": "Mira"})

    def test_cli_parse_error_returns_two_without_partial_stdout(self):
        stdout, stderr = io.StringIO(), io.StringIO()
        with patch("sys.stdin", io.StringIO('{"a": }')), contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            self.assertEqual(main(["-"]), 2)
        self.assertEqual(stdout.getvalue(), "")
        self.assertIn("invalid JSON", stderr.getvalue())

    def test_cli_missing_file_returns_two(self):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            self.assertEqual(main(["missing.json"]), 2)
        self.assertEqual(stdout.getvalue(), "")
        self.assertIn("FileNotFoundError", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
