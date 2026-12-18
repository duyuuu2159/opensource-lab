import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from textstat.core import analyze_text
from textstat.__main__ import main


class TextStatTests(unittest.TestCase):
    def test_empty_text(self):
        self.assertEqual(analyze_text("")["lines"], 0)

    def test_character_counts_include_and_exclude_space(self):
        data = analyze_text("a b\n")
        self.assertEqual(data["characters"], 4)
        self.assertEqual(data["characters_without_whitespace"], 2)

    def test_line_counts(self):
        data = analyze_text("one\n\n two\n")
        self.assertEqual((data["lines"], data["nonempty_lines"]), (3, 2))

    def test_han_count(self):
        data = analyze_text("中文A字")
        self.assertEqual(data["han_characters"], 3)

    def test_unicode_tokens_and_casefold(self):
        data = analyze_text("Hello hello café CAFÉ")
        self.assertEqual(data["words"], 4)
        self.assertEqual(data["top_words"][0], {"word": "café", "count": 2})

    def test_cjk_contiguous_run_is_one_token(self):
        self.assertEqual(analyze_text("你好，世界")["words"], 2)

    def test_punctuation_separates_words(self):
        self.assertEqual(analyze_text("a-b_c")["words"], 2)

    def test_top_count_ties_are_lexical(self):
        self.assertEqual(analyze_text("z a b", top=2)["top_words"], [{"word": "a", "count": 1}, {"word": "b", "count": 1}])

    def test_zero_and_negative_top(self):
        self.assertEqual(analyze_text("a b", top=0)["top_words"], [])
        with self.assertRaises(ValueError):
            analyze_text("a", top=-1)

    def test_cli_stdin_json(self):
        stdout = io.StringIO()
        # Exercise the real stdin path without subprocess state leakage.
        import unittest.mock
        with unittest.mock.patch("sys.stdin", io.StringIO("你好")), contextlib.redirect_stdout(stdout):
            self.assertEqual(main(["-"]), 0)
        self.assertEqual(json.loads(stdout.getvalue())["han_characters"], 2)

    def test_cli_bom_file(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "bom.txt"
            path.write_bytes(b"\xef\xbb\xbfhello")
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                self.assertEqual(main([str(path)]), 0)
            self.assertEqual(json.loads(stdout.getvalue())["characters"], 5)

    def test_cli_missing_file(self):
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            self.assertEqual(main(["missing.txt"]), 2)


if __name__ == "__main__":
    unittest.main()
