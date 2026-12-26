import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"


class CommandLineTests(unittest.TestCase):
    def run_sample(self, work, *options, stdout_encoding="utf-8", read_encoding="utf-8"):
        environment = os.environ.copy()
        environment["PYTHONPATH"] = str(ROOT / "src")
        environment["PYTHONIOENCODING"] = stdout_encoding
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "tileloom",
                str(EXAMPLES / "low-tide.png"),
                "--width",
                "54",
                "--colors",
                "12",
                "--tile",
                "27",
                "36",
                "--title",
                "Low Tide",
                *options,
                "-o",
                "out",
            ],
            cwd=work,
            env=environment,
            capture_output=True,
            encoding=read_encoding,
            check=False,
            timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)
        self.assertEqual(result.stderr, "")
        summary, book = result.stdout.splitlines()
        self.assertEqual(book, str(Path("out/print.html")))
        return summary

    def test_documented_module_command_exports_the_complete_sample_book(self):
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            output = work / "out"
            self.assertEqual(
                self.run_sample(work),
                "54 × 72 格 | 已填 3568 格 | 12 色 | 4 张图纸 + 总览",
            )
            self.assertTrue((output / "print.html").is_file())
            self.assertEqual(len(list(output.glob("chart-*.svg"))), 4)

            pattern = json.loads((output / "pattern.json").read_text(encoding="utf-8"))
            self.assertEqual(pattern["format"], "tileloom.pattern/v1")
            self.assertEqual(pattern["grid"], {"width": 54, "height": 72, "blank": "."})
            self.assertEqual(len(pattern["palette"]), 12)
            self.assertEqual(sum(item["cells"] for item in pattern["palette"]), 3568)
            self.assertEqual(len(pattern["pages"]), 4)

    def test_chinese_summary_falls_back_to_utf8_for_legacy_western_pipes(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(
                self.run_sample(Path(folder), stdout_encoding="cp1252"),
                "54 × 72 格 | 已填 3568 格 | 12 色 | 4 张图纸 + 总览",
            )

    def test_chinese_summary_respects_gbk_pipes(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(
                self.run_sample(Path(folder), stdout_encoding="gbk", read_encoding="gbk"),
                "54 × 72 格 | 已填 3568 格 | 12 色 | 4 张图纸 + 总览",
            )

    def test_explicit_english_keeps_english_cli_summary(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(
                self.run_sample(Path(folder), "--language", "en"),
                "54 x 72 | 3568 filled | 12 colors | 4 sheets + overview",
            )


if __name__ == "__main__":
    unittest.main()
