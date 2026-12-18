import contextlib
import io
import json
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from release_notes.core import parse_input, render_json, render_markdown
from release_notes.__main__ import main


class ReleaseNotesTests(unittest.TestCase):
    def test_feat_scope(self):
        record = parse_input("feat(api): add search")[0]
        self.assertEqual((record["type"], record["scope"], record["subject"]), ("feat", "api", "add search"))

    def test_breaking_marker(self):
        self.assertTrue(parse_input("feat!: remove old API")[0]["breaking"])

    def test_categories_and_order(self):
        result = render_json(parse_input("fix: patch\nfeat: add\ncustom: note"))
        self.assertEqual([section["type"] for section in result["sections"]], ["feat", "fix", "other"])

    def test_unknown_type_goes_other(self):
        self.assertEqual(parse_input("build: compile")[0]["type"], "other")

    def test_unicode_subject_is_preserved(self):
        self.assertIn("加入搜尋", render_markdown(parse_input("feat: 加入搜尋")))

    def test_hash_from_json(self):
        item = parse_input('[{"subject":"fix: typo","hash":"abc123"}]')[0]
        self.assertEqual(item["hash"], "abc123")

    def test_invalid_json_shape_raises(self):
        with self.assertRaises(ValueError):
            parse_input('[1]')

    def test_empty_input_markdown(self):
        self.assertIn("No changes", render_markdown([]))

    def test_markdown_version_scope_and_breaking(self):
        markdown = render_markdown(parse_input("feat(api)!: migrate"), "2.0")
        self.assertIn("Release 2.0", markdown)
        self.assertIn("BREAKING", markdown)
        self.assertIn("api", markdown)

    def test_cli_stdin_json(self):
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout), patch("sys.stdin", io.StringIO("feat: hello")):
            self.assertEqual(main(["-", "--format", "json"]), 0)
        self.assertEqual(json.loads(stdout.getvalue())["sections"][0]["type"], "feat")

    def test_cli_missing_file(self):
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            self.assertEqual(main(["missing.txt"]), 2)


if __name__ == "__main__":
    unittest.main()
