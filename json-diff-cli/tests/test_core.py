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


if __name__ == "__main__":
    unittest.main()
