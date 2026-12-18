"""Unit and command-line tests for loglens."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from loglens import summarize_lines


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class SummarizeLinesTests(unittest.TestCase):
    def test_normal_records_count_case_insensitively(self) -> None:
        result = summarize_lines([
            '{"level":"INFO","message":"started"}\n',
            '{"level":"error"}\n',
            '{"level":"Info"}\n',
        ])
        self.assertEqual(result, {
            "total": 3,
            "levels": {"error": 1, "info": 2},
            "invalid_json": 0,
        })

    def test_missing_and_non_string_levels_are_unknown(self) -> None:
        result = summarize_lines([
            '{"message":"no level"}\n',
            '{"level":5}\n',
            '["not", "an", "object"]\n',
        ])
        self.assertEqual(result["levels"], {"unknown": 3})
        self.assertEqual(result["total"], 3)

    def test_invalid_json_lines_are_counted(self) -> None:
        result = summarize_lines([
            '{"level":"info"}\n',
            "{bad json}\n",
            "\n",
            '{"level":NaN}\n',
        ])
        self.assertEqual(result, {
            "total": 1,
            "levels": {"info": 1},
            "invalid_json": 3,
        })

    def test_filter_is_case_insensitive_and_keeps_invalid_count(self) -> None:
        result = summarize_lines([
            '{"level":"INFO"}\n',
            '{"level":"Error"}\n',
            '{"message":"unknown"}\n',
            "not json\n",
        ], level="eRrOr")
        self.assertEqual(result, {
            "total": 1,
            "levels": {"error": 1},
            "invalid_json": 1,
        })


class CliTests(unittest.TestCase):
    def run_cli(self, *args: str, input_text: str | None = None) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-B", "-m", "loglens", *args],
            cwd=PROJECT_ROOT,
            input=input_text,
            text=True,
            capture_output=True,
            check=False,
        )

    def test_stdin_cli_emits_stable_json(self) -> None:
        result = self.run_cli("-", input_text='{"level":"WARN"}\n{bad}\n')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertEqual(json.loads(result.stdout), {
            "total": 1,
            "levels": {"warn": 1},
            "invalid_json": 1,
        })
        self.assertEqual(result.stdout, json.dumps(
            {"invalid_json": 1, "levels": {"warn": 1}, "total": 1},
            ensure_ascii=False, sort_keys=True, indent=2,
        ) + "\n")

    def test_file_cli_with_level_filter(self) -> None:
        with tempfile.TemporaryDirectory(dir=PROJECT_ROOT / "tests") as temp_dir:
            input_path = Path(temp_dir) / "input.jsonl"
            input_path.write_text('{"level":"info"}\n{"level":"ERROR"}\n', encoding="utf-8")
            result = self.run_cli(str(input_path), "--level", "error")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["levels"], {"error": 1})

    def test_missing_file_has_clear_error_and_nonzero_exit(self) -> None:
        missing = PROJECT_ROOT / "tests" / "does-not-exist.jsonl"
        result = self.run_cli(str(missing))
        self.assertEqual(result.returncode, 2)
        self.assertIn("loglens: error reading", result.stderr)
        self.assertIn(str(missing), result.stderr)
        self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    unittest.main()