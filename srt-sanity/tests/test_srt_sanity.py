"""Tests for srt-sanity."""
from __future__ import annotations
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from srt_sanity import Cue, DEFAULT_CPS_LIMIT, __version__, check_srt, report_json
from srt_sanity.__main__ import build_parser, main

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def cue(index: int, start: str = "00:00:01,000", end: str = "00:00:03,000", text: str = "Hello") -> str:
    return f"{index}\n{start} --> {end}\n{text}"


def srt(*blocks: str) -> str:
    return "\n\n".join(blocks) + "\n"


def codes(report):
    return [item["code"] for item in report["findings"]]


class CoreTests(unittest.TestCase):
    def test_clean_two_cues(self):
        report = check_srt(srt(cue(1), cue(2, "00:00:03,000", "00:00:05,500", "Second line")))
        self.assertEqual(report["findings"], [])
        self.assertEqual(len(report["cues"]), 2)
        self.assertEqual(report["summary"]["cues"], 2)
        self.assertEqual(report["summary"]["total"], 0)
        first = report["cues"][0]
        self.assertEqual(first, {"index": 1, "start": "00:00:01,000", "end": "00:00:03,000", "duration_ms": 2000, "text": "Hello"})
        self.assertEqual(report["summary"], {"cues": 2, "total": 0, "errors": 0, "warnings": 0, "by_code": {}})

    def test_bom_and_crlf_and_cr(self):
        text = "\ufeff" + srt(cue(1), cue(2, "00:00:03,000", "00:00:04,000")).replace("\n", "\r\n")
        report = check_srt(text)
        self.assertEqual(codes(report), [])
        self.assertEqual(len(report["cues"]), 2)
        self.assertNotIn("\ufeff", report["cues"][0]["text"])
        lf = check_srt(srt(cue(1), cue(2, "00:00:03,000", "00:00:04,000")))
        self.assertEqual(report["cues"], lf["cues"])

    def test_multiline_text_preserved(self):
        report = check_srt(srt(cue(1, text="First line\nSecond line")))
        self.assertEqual(report["cues"][0]["text"], "First line\nSecond line")
        self.assertEqual(codes(report), [])

    def test_non_sequential_index(self):
        report = check_srt(srt(cue(1), cue(3, "00:00:03,000", "00:00:04,000")))
        self.assertEqual(codes(report), ["index_not_sequential"])
        self.assertEqual(report["findings"][0]["cue_index"], 3)

    def test_missing_index(self):
        report = check_srt(srt("00:00:01,000 --> 00:00:03,000\nHello"))
        self.assertIn("missing_index", codes(report))
        self.assertEqual(report["cues"][0]["index"], None)

    def test_malformed_timecode_variants(self):
        for bad in ("00:00:01.000 --> 00:00:03,000", "0:00:01,000 --> 00:00:03,000", "00:00:01,000-->00:00:03,000", "00:00:01,000 --> 00:00:03,000 extra", "00:00:01,000 -> 00:00:03,000", "00:00:61,000 --> 00:00:62,000"):
            with self.subTest(bad=bad):
                self.assertIn("malformed_timecode", codes(check_srt(srt(f"1\n{bad}\nHello"))))

    def test_end_not_after_start(self):
        report = check_srt(srt(cue(1, "00:00:03,000", "00:00:03,000"), cue(2, "00:00:04,000", "00:00:03,000")))
        self.assertEqual(codes(report).count("end_not_after_start"), 2)

    def test_overlap_warning_uses_previous_end_time(self):
        report = check_srt(srt(cue(1, "00:00:01,000", "00:00:04,000"), cue(2, "00:00:03,000", "00:00:05,000")))
        self.assertEqual(codes(report), ["overlapping_cues"])
        finding = report["findings"][0]
        self.assertEqual(finding["severity"], "warning")
        self.assertIn("00:00:04,000", finding["detail"])
        self.assertEqual(finding["cue_index"], 2)

    def test_touching_cues_do_not_overlap(self):
        report = check_srt(srt(cue(1, "00:00:01,000", "00:00:03,000"), cue(2, "00:00:03,000", "00:00:04,000")))
        self.assertEqual(codes(report), [])

    def test_empty_text_is_reported(self):
        report = check_srt(srt("1\n00:00:01,000 --> 00:00:03,000\n"))
        self.assertIn("empty_text", codes(report))
        self.assertEqual(report["summary"]["errors"], 1)

    def test_missing_timecode(self):
        report = check_srt(srt("1"))
        self.assertEqual(codes(report), ["missing_timecode"])

    def test_cps_disabled_by_default(self):
        text = srt(cue(1, "00:00:01,000", "00:00:02,000", "x" * 100))
        self.assertEqual(codes(check_srt(text)), [])

    def test_cps_warning_and_custom_limit(self):
        text = srt(cue(1, "00:00:01,000", "00:00:02,000", "x" * 25))
        report = check_srt(text, check_cps=True)
        self.assertEqual(codes(report), ["cps_exceeded"])
        self.assertEqual(report["findings"][0]["severity"], "warning")
        self.assertEqual(report["findings"][0]["characters"], 25)
        self.assertEqual(codes(check_srt(text, check_cps=True, cps_limit=26)), [])

    def test_cps_multiline_characters_exclude_newline(self):
        text = srt(cue(1, "00:00:01,000", "00:00:03,000", "abcd\nef"))
        report = check_srt(text, check_cps=True, cps_limit=6)
        self.assertEqual(codes(report), [])
        self.assertEqual(codes(check_srt(text, check_cps=True, cps_limit=4)), [])
        self.assertEqual(codes(check_srt(text, check_cps=True, cps_limit=3)), ["cps_exceeded"])

    def test_invalid_options(self):
        for kwargs in ({"cps_limit": 0}, {"cps_limit": -1}, {"cps_limit": True}, {"cps_limit": 1.5}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                check_srt("", **kwargs)
        with self.assertRaises(TypeError):
            check_srt(None)

    def test_report_stable_and_report_json_roundtrip(self):
        text = srt(cue(2), cue(1))
        first = check_srt(text, source="x.srt")
        second = check_srt(text, source="x.srt")
        self.assertEqual(first, second)
        serialized = report_json(first)
        self.assertEqual(json.loads(serialized), first)
        self.assertTrue(serialized.endswith("\n"))

    def test_empty_input_is_clean(self):
        report = check_srt("")
        self.assertEqual(report["cues"], [])
        self.assertEqual(report["findings"], [])


class CliTests(unittest.TestCase):
    def run_main(self, argv, stdin_text=""):
        out, err = io.StringIO(), io.StringIO()
        with patch("sys.stdin", io.StringIO(stdin_text)), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_cli_file_clean_and_read_only(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp) / "a.srt"
            original = srt(cue(1)).encode("utf-8")
            p.write_bytes(original)
            code, out, err = self.run_main([str(p)])
            self.assertEqual((code, err), (0, ""))
            self.assertEqual(json.loads(out)["cues"][0]["index"], 1)
            self.assertEqual(p.read_bytes(), original)

    def test_cli_finding_exit_one(self):
        code, out, err = self.run_main([], srt(cue(1), cue(1, "00:00:03,000", "00:00:04,000")))
        self.assertEqual(code, 1)
        self.assertEqual(err, "")
        self.assertIn("index_not_sequential", codes(json.loads(out)))

    def test_cli_stdin_dash_and_default(self):
        for args in ([], ["-"]):
            with self.subTest(args=args):
                code, out, err = self.run_main(args, srt(cue(1)))
                self.assertEqual((code, err), (0, ""))

    def test_cli_check_cps(self):
        code, out, err = self.run_main(["--check-cps", "--cps-limit", "2"], srt(cue(1, "00:00:01,000", "00:00:02,000", "abcdef")))
        self.assertEqual(code, 1)
        self.assertEqual(codes(json.loads(out)), ["cps_exceeded"])

    def test_cli_missing_file_and_invalid_utf8_exit_two(self):
        with tempfile.TemporaryDirectory() as temp:
            missing = Path(temp) / "missing.srt"
            bad = Path(temp) / "bad.srt"
            bad.write_bytes(b"\xff\xfe")
            for p in (missing, bad):
                with self.subTest(path=p):
                    code, out, err = self.run_main([str(p)])
                    self.assertEqual((code, out), (2, ""))
                    self.assertIn("srt-sanity: cannot read input", err)

    def test_cli_invalid_utf8_stdin_exit_two(self):
        stdin = type("FakeStdin", (), {"buffer": io.BytesIO(b"\xff")})()
        out, err = io.StringIO(), io.StringIO()
        with patch("sys.stdin", stdin), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(["-"])
        self.assertEqual((code, out.getvalue()), (2, ""))
        self.assertIn("UnicodeDecodeError", err.getvalue())

    def test_parser_options_and_version(self):
        parser = build_parser()
        args = parser.parse_args(["--check-cps", "--cps-limit", "30", "x.srt"])
        self.assertEqual((args.file, args.check_cps, args.cps_limit), ("x.srt", True, 30))
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), self.assertRaises(SystemExit) as caught:
            main(["--version"])
        self.assertEqual(caught.exception.code, 0)
        self.assertEqual(stdout.getvalue().strip(), "srt-sanity " + __version__)
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as caught:
            main(["--cps-limit", "0"])
        self.assertEqual(caught.exception.code, 2)

    def test_subprocess_invocation(self):
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        result = subprocess.run([sys.executable, "-B", "-m", "srt_sanity", "-"], input=srt(cue(1)).encode("utf-8"), cwd=PROJECT_ROOT, env=env, capture_output=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["summary"]["cues"], 1)


if __name__ == "__main__":
    unittest.main()
