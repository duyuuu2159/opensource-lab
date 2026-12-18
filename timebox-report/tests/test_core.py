import contextlib
import csv
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from timebox_report.core import build_report, parse_fixed_timezone

PROJECT_ROOT = Path(__file__).resolve().parents[1]


class TimeboxTests(unittest.TestCase):
    def make_csv(self, text):
        temp = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="", suffix=".csv", dir=PROJECT_ROOT / "tests", delete=False)
        temp.write(text); temp.close()
        self.addCleanup(lambda: Path(temp.name).unlink(missing_ok=True))
        return Path(temp.name)

    def test_default_offset_and_minutes(self):
        report = build_report(self.make_csv("start,end,project\n2026-01-01T09:00,2026-01-01T10:30,work\n"))
        self.assertEqual(report["total_minutes"], 90)
        self.assertEqual(report["daily"][0]["date"], "2026-01-01")

    def test_cross_midnight_splits_by_day(self):
        report = build_report(self.make_csv("start,end,project\n2026-01-01T23:30,2026-01-02T00:30,work\n"))
        self.assertEqual([entry["minutes"] for entry in report["daily"]], [30, 30])

    def test_aware_times_group_in_requested_fixed_offset(self):
        report = build_report(self.make_csv("start,end,project\n2026-01-01T23:30:00-05:00,2026-01-02T00:30:00-05:00,work\n"), "+08:00")
        self.assertEqual(report["daily"][0]["date"], "2026-01-02")

    def test_invalid_timezone_format(self):
        with self.assertRaises(ValueError):
            parse_fixed_timezone("Asia/Taipei")

    def test_timezone_range(self):
        with self.assertRaises(ValueError):
            parse_fixed_timezone("+14:01")

    def test_mixed_naive_and_aware_pair_is_invalid(self):
        report = build_report(self.make_csv("start,end,project\n2026-01-01T09:00,2026-01-01T10:00:00Z,work\n"))
        self.assertEqual(report["invalid_rows"][0]["row"], 2)

    def test_end_before_start_is_invalid(self):
        report = build_report(self.make_csv("start,end,project\n2026-01-01T10:00,2026-01-01T09:00,work\n"))
        self.assertIn("later", report["invalid_rows"][0]["reason"])

    def test_overlapping_rows_are_reported(self):
        report = build_report(self.make_csv("start,end,project\n2026-01-01T09:00,2026-01-01T10:00,a\n2026-01-01T09:30,2026-01-01T10:30,b\n"))
        self.assertEqual(report["overlaps"], [{"rows": [2, 3]}])

    def test_touching_rows_do_not_overlap(self):
        report = build_report(self.make_csv("start,end,project\n2026-01-01T09:00,2026-01-01T10:00,a\n2026-01-01T10:00,2026-01-01T11:00,b\n"))
        self.assertEqual(report["overlaps"], [])

    def test_zero_duration_invalid(self):
        report = build_report(self.make_csv("start,end,project\n2026-01-01T09:00,2026-01-01T09:00,a\n"))
        self.assertEqual(len(report["invalid_rows"]), 1)

    def test_missing_headers_rejected(self):
        path = self.make_csv("start,project\n2026-01-01,work\n")
        with self.assertRaises(ValueError):
            build_report(path)

    def test_cli_returns_json(self):
        path = self.make_csv("start,end,project\n2026-01-01T09:00,2026-01-01T10:00,a\n")
        result = subprocess.run([sys.executable, "-B", "-m", "timebox_report", str(path)], cwd=PROJECT_ROOT, text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["entries"], 1)

    def test_cli_missing_file_exit_two(self):
        result = subprocess.run([sys.executable, "-B", "-m", "timebox_report", "absent.csv"], cwd=PROJECT_ROOT, text=True, capture_output=True)
        self.assertEqual(result.returncode, 2)


if __name__ == "__main__":
    unittest.main()
