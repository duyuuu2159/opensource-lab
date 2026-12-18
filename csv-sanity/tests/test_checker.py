from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from csv_sanity import analyze_csv


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class AnalyzeCsvTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory(
            prefix=".csv-sanity-test-", dir=PROJECT_ROOT
        )
        self.addCleanup(self.temp_dir.cleanup)
        self.root = Path(self.temp_dir.name)

    def make_file(self, name: str, content: bytes) -> Path:
        path = self.root / name
        path.write_bytes(content)
        return path

    def test_clean_table_and_read_only_input(self) -> None:
        original = b"name,age\nAda,37\nLin,40\n"
        path = self.make_file("clean.csv", original)

        report = analyze_csv(path)

        self.assertEqual(report["data_rows"], 2)
        self.assertEqual(report["field_count"], 2)
        self.assertFalse(report["issues_found"])
        self.assertEqual(path.read_bytes(), original)

    def test_utf8_bom_is_removed_from_first_header(self) -> None:
        path = self.make_file("bom.csv", b"\xef\xbb\xbfname,age\nAda,37\n")

        report = analyze_csv(path)

        self.assertEqual(report["field_count"], 2)
        self.assertFalse(report["issues_found"])

    def test_empty_header_is_reported(self) -> None:
        path = self.make_file("empty-header.csv", b"name,,age\nAda,Lee,37\n")

        report = analyze_csv(path)

        self.assertEqual(report["empty_header_columns"], [2])
        self.assertTrue(report["issues_found"])

    def test_duplicate_header_is_reported_with_columns(self) -> None:
        path = self.make_file("duplicate.csv", b"name,age,name\nAda,37,A\n")

        report = analyze_csv(path)

        self.assertEqual(
            report["duplicate_headers"],
            [{"name": "name", "columns": [1, 3]}],
        )
        self.assertTrue(report["issues_found"])

    def test_short_row_reports_physical_line(self) -> None:
        path = self.make_file("short.csv", b"a,b\n\n1\n")

        report = analyze_csv(path)

        self.assertEqual(report["data_rows"], 1)
        self.assertEqual(
            report["mismatched_rows"],
            [{
                "physical_line": 3,
                "physical_line_end": 3,
                "expected_fields": 2,
                "actual_fields": 1,
            }],
        )

    def test_blank_lines_are_skipped(self) -> None:
        path = self.make_file("blank-lines.csv", b"name\n\nAda\n\n")

        report = analyze_csv(path)

        self.assertEqual(report["data_rows"], 1)
        self.assertEqual(report["mismatched_rows"], [])

    def test_non_comma_delimiter(self) -> None:
        path = self.make_file("pipe.csv", b"name|age\nAda|37\n")

        report = analyze_csv(path, delimiter="|")

        self.assertEqual(report["delimiter"], "|")
        self.assertEqual(report["field_count"], 2)
        self.assertEqual(report["data_rows"], 1)
        self.assertFalse(report["issues_found"])

    def test_empty_file_has_no_records(self) -> None:
        path = self.make_file("empty.csv", b"")

        report = analyze_csv(path)

        self.assertFalse(report["has_header"])
        self.assertEqual(report["field_count"], 0)
        self.assertEqual(report["data_rows"], 0)

    def test_invalid_utf8_propagates_decoding_error(self) -> None:
        path = self.make_file("invalid.csv", b"a,b\n\xff\n")

        with self.assertRaises(UnicodeDecodeError):
            analyze_csv(path)


if __name__ == "__main__":
    unittest.main()
