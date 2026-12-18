from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class CliTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory(
            prefix=".csv-sanity-cli-test-", dir=PROJECT_ROOT
        )
        self.addCleanup(self.temp_dir.cleanup)
        self.root = Path(self.temp_dir.name)

    def run_cli(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-m", "csv_sanity", *args],
            cwd=PROJECT_ROOT,
            text=True,
            encoding="utf-8",
            capture_output=True,
            check=False,
        )

    def test_clean_file_exits_zero_and_emits_json(self) -> None:
        path = self.root / "clean.csv"
        path.write_text("a,b\n1,2\n", encoding="utf-8")

        result = self.run_cli(str(path))

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["data_rows"], 1)

    def test_findings_exit_one(self) -> None:
        path = self.root / "bad.csv"
        path.write_text("a,b\n1\n", encoding="utf-8")

        result = self.run_cli(str(path))

        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)["mismatched_rows"][0]["physical_line"], 2)

    def test_cli_accepts_one_character_delimiter(self) -> None:
        path = self.root / "pipe.csv"
        path.write_text("a|b\n1|2\n", encoding="utf-8")

        result = self.run_cli("--delimiter", "|", str(path))

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["field_count"], 2)

    def test_read_error_exits_two_with_clear_message(self) -> None:
        path = self.root / "invalid.csv"
        path.write_bytes(b"a,b\n\xff\n")

        result = self.run_cli(str(path))

        self.assertEqual(result.returncode, 2)
        self.assertIn("invalid UTF-8", result.stderr)
        self.assertIn(str(path), result.stderr)


if __name__ == "__main__":
    unittest.main()
