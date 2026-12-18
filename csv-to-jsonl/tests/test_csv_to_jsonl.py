from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from csv_to_jsonl.core import CsvToJsonlError, convert_text
from csv_to_jsonl.__main__ import main

PROJECT_ROOT = Path(__file__).resolve().parents[1]


class ConvertTextTests(unittest.TestCase):
    def test_converts_rows_to_compact_jsonl(self):
        result = convert_text("name,age\nAda,37\nLin,20\n")
        self.assertEqual(result, '{"name":"Ada","age":"37"}\n{"name":"Lin","age":"20"}\n')

    def test_header_field_order_is_preserved(self):
        record = json.loads(convert_text("z,a\n1,2\n"))
        self.assertEqual(list(record), ["z", "a"])

    def test_unicode_is_emitted_without_ascii_escaping(self):
        result = convert_text("word\n你好\n")
        self.assertIn("你好", result)
        self.assertNotIn("\\u4f60", result)

    def test_custom_delimiter(self):
        self.assertEqual(json.loads(convert_text("a|b\nx|y\n", "|")), {"a": "x", "b": "y"})

    def test_blank_physical_rows_are_skipped(self):
        self.assertEqual(convert_text("a,b\n\n1,2\n"), '{"a":"1","b":"2"}\n')

    def test_empty_header_rejected_with_line_number(self):
        with self.assertRaisesRegex(CsvToJsonlError, r"line 1:.*empty header column\(s\) 2"):
            convert_text("a, ,c\n1,2,3\n")

    def test_duplicate_header_rejected_with_line_number(self):
        with self.assertRaisesRegex(CsvToJsonlError, r"line 1:.*duplicate header"):
            convert_text("name,name\nAda,Lin\n")

    def test_short_row_rejected_with_line_number(self):
        with self.assertRaisesRegex(CsvToJsonlError, r"line 2: expected 2 field\(s\), got 1"):
            convert_text("a,b\n1\n")

    def test_long_row_rejected_with_line_number(self):
        with self.assertRaisesRegex(CsvToJsonlError, r"line 2: expected 1 field\(s\), got 2"):
            convert_text("a\nx,y\n")

    def test_malformed_quoted_field_has_line_number(self):
        with self.assertRaisesRegex(CsvToJsonlError, r"line 2: invalid CSV syntax"):
            convert_text('a\n"unterminated\n')

    def test_empty_input_has_no_header_error(self):
        with self.assertRaisesRegex(CsvToJsonlError, r"line 1: missing CSV header"):
            convert_text("")

    def test_invalid_delimiter_rejected(self):
        for delimiter in ("", ",,", "\n", '"'):
            with self.subTest(delimiter=delimiter), self.assertRaises(CsvToJsonlError):
                convert_text("a\n1\n", delimiter)


class CliTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix=".csv-to-jsonl-test-", dir=PROJECT_ROOT / "tests")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def run_cli(self, *args: str, input_text: str | None = None) -> subprocess.CompletedProcess[str]:
        env = os.environ.copy()
        env.update({"PYTHONDONTWRITEBYTECODE": "1", "TEMP": str(self.root), "TMP": str(self.root), "TMPDIR": str(self.root)})
        return subprocess.run(
            [sys.executable, "-B", "-m", "csv_to_jsonl", *args],
            cwd=PROJECT_ROOT, env=env, input=input_text, text=True, encoding="utf-8",
            capture_output=True, check=False,
        )

    def test_stdin_and_output_file(self):
        output = self.root / "result.jsonl"
        result = self.run_cli("-", "--output", str(output), input_text="a,b\n1,2\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(output.read_text(encoding="utf-8"), '{"a":"1","b":"2"}\n')
        self.assertEqual(result.stdout, "")

    def test_bom_file_and_custom_delimiter(self):
        source = self.root / "input.csv"
        source.write_bytes(b"\xef\xbb\xbfa|b\nx|y\n")
        result = self.run_cli(str(source), "--delimiter", "|")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {"a": "x", "b": "y"})
        self.assertEqual(source.read_bytes(), b"\xef\xbb\xbfa|b\nx|y\n")

    def test_invalid_csv_emits_no_partial_stdout(self):
        result = self.run_cli("-", input_text="a,b\n1,2\n3\n")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("line 3", result.stderr)

    def test_invalid_input_preserves_existing_output(self):
        output = self.root / "result.jsonl"
        output.write_text("keep me\n", encoding="utf-8")
        result = self.run_cli("-", "--output", str(output), input_text="a\n1,2\n")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(output.read_text(encoding="utf-8"), "keep me\n")

    def test_output_cannot_overwrite_input(self):
        source = self.root / "input.csv"
        source.write_text("a\n1\n", encoding="utf-8")
        result = self.run_cli(str(source), "--output", str(source))
        self.assertEqual(result.returncode, 2)
        self.assertEqual(source.read_text(encoding="utf-8"), "a\n1\n")

    def test_invalid_utf8_reports_error(self):
        source = self.root / "invalid.csv"
        source.write_bytes(b"a\n\xff")
        result = self.run_cli(str(source))
        self.assertEqual(result.returncode, 2)
        self.assertIn("utf-8", result.stderr.lower())
        self.assertEqual(result.stdout, "")

    def test_help(self):
        result = self.run_cli("--help")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stderr, "")
        self.assertIn("--delimiter", result.stdout)
        self.assertIn("--output", result.stdout)

    def test_cli_output_is_written_only_after_full_validation(self):
        source = self.root / "input.csv"
        source.write_text("a,b\n1,2\n3\n", encoding="utf-8")
        output = self.root / "result.jsonl"
        output.write_text("previous\n", encoding="utf-8")
        result = self.run_cli(str(source), "--output", str(output))
        self.assertEqual(result.returncode, 2)
        self.assertEqual(output.read_text(encoding="utf-8"), "previous\n")


if __name__ == "__main__":
    unittest.main()
