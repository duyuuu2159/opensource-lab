import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from markdown_toc.core import extract_headings, render_toc, update_document
from markdown_toc.__main__ import main


class MarkdownTocTests(unittest.TestCase):
    def test_atx_levels_and_indentation(self):
        markdown = "# One\n### Three\n## Two\n"
        self.assertEqual(render_toc(markdown), "- [One](#one)\n    - [Three](#three)\n  - [Two](#two)")

    def test_fenced_backtick_code_is_ignored(self):
        markdown = "# Real\n```python\n# Hidden\n```\n## Next\n"
        self.assertEqual([item["title"] for item in extract_headings(markdown)], ["Real", "Next"])

    def test_fenced_tilde_code_is_ignored(self):
        self.assertEqual(render_toc("~~~md\n# Hidden\n~~~\n# Visible"), "- [Visible](#visible)")

    def test_duplicate_titles_get_incremental_slugs(self):
        headings = extract_headings("# Repeat\n# Repeat\n# Repeat")
        self.assertEqual([item["slug"] for item in headings], ["repeat", "repeat-1", "repeat-2"])

    def test_unicode_and_punctuation_slug(self):
        item = extract_headings("# Café & 中文!")[0]
        self.assertEqual(item["slug"], "café-中文")

    def test_inline_markup_uses_visible_title(self):
        item = extract_headings("## **Read `the docs`** and [guide](https://example.test)")[0]
        self.assertEqual(item["title"], "Read the docs and guide")

    def test_closing_hashes_are_removed(self):
        self.assertEqual(extract_headings("## Header ###")[0]["title"], "Header")

    def test_empty_headings_are_kept(self):
        self.assertEqual(extract_headings("###")[0]["slug"], "")

    def test_replace_existing_markers(self):
        text = "# Title\n\n<!-- toc:start -->\nold\n<!-- toc:end -->\n\n## Sub"
        updated = update_document(text)
        self.assertIn("<!-- toc:start -->\n- [Title](#title)\n  - [Sub](#sub)\n<!-- toc:end -->", updated)
        self.assertNotIn("old", updated)

    def test_missing_markers_are_appended(self):
        updated = update_document("# Title")
        self.assertTrue(updated.endswith("<!-- toc:end -->\n"))
        self.assertIn("- [Title](#title)", updated)

    def test_malformed_markers_are_rejected(self):
        with self.assertRaises(ValueError):
            update_document("<!-- toc:end -->\n<!-- toc:start -->")
        with self.assertRaises(ValueError):
            update_document("<!-- toc:start -->")

    def test_stdout_does_not_modify_source(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "doc.md"
            source.write_text("# Original", encoding="utf-8")
            before = source.read_bytes()
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(main([str(source)]), 0)
            self.assertEqual(source.read_bytes(), before)
            self.assertEqual(output.getvalue(), "- [Original](#original)\n")

    def test_output_creates_copy_without_overwriting_source(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "doc.md"
            target = Path(temp) / "toc.md"
            source.write_text("# Title", encoding="utf-8")
            self.assertEqual(main([str(source), "--output", str(target)]), 0)
            self.assertEqual(source.read_text(encoding="utf-8"), "# Title")
            self.assertIn("toc:start", target.read_text(encoding="utf-8"))

    def test_replace_writes_updated_source(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "doc.md"
            source.write_text("# Title", encoding="utf-8")
            self.assertEqual(main([str(source), "--replace"]), 0)
            self.assertIn("- [Title](#title)", source.read_text(encoding="utf-8"))

    def test_missing_source_returns_two(self):
        error = io.StringIO()
        with contextlib.redirect_stderr(error):
            self.assertEqual(main(["missing.md"]), 2)


if __name__ == "__main__":
    unittest.main()
