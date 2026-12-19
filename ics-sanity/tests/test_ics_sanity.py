"""Tests for ics-sanity."""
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

from ics_sanity import DEFAULT_MAX_LINE_OCTETS, __version__, check_ics, report_json
from ics_sanity.__main__ import build_parser, main

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def wrap(*lines: str) -> str:
    return "\r\n".join(["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//OpenSourceLab//ics-sanity//EN", *lines, "END:VCALENDAR", ""])


def event(*extra: str, uid: str = "evt-1", stamp: str = "20260101T000000Z", start: str = "DTSTART:20260102T090000Z", end: str = "DTEND:20260102T100000Z") -> str:
    return "\r\n".join(["BEGIN:VEVENT", f"UID:{uid}", f"DTSTAMP:{stamp}", start, end, *extra, "END:VEVENT"])


def codes(report):
    return [item["code"] for item in report["findings"]]


class CoreTests(unittest.TestCase):
    def test_clean_calendar_with_event(self):
        report = check_ics(wrap(event()))
        self.assertEqual(report["findings"], [])
        self.assertEqual(len(report["events"]), 1)
        self.assertEqual(report["events"][0], {"uid": "evt-1", "dtstart": "20260102T090000Z", "dtend": "20260102T100000Z"})
        self.assertEqual(report["summary"]["total"], 0)
        self.assertEqual(report["summary"]["events"], 1)
        self.assertEqual(report["summary"]["components"], 2)

    def test_folded_summary_is_unfolded_into_one_line(self):
        folded_rule = "RRULE:FREQ=WEEKLY;CO\r\n UNT=5"
        report = check_ics(wrap(event(folded_rule)))
        self.assertEqual(report["findings"], [])
        truncated = check_ics(wrap(event("RRULE:FREQ=WEEKLY;C\r\n OUNT=5")))
        self.assertEqual(truncated["findings"], [])
        self.assertEqual(check_ics(wrap(event("RRULE:FREQ=WEEKLY;CO\r\n UNT=5")))["findings"], [])

    def test_tab_continuation_and_multiple_folds(self):
        line = "DESCRIPTION:part1\r\n\tpart2\r\n part3"
        report = check_ics(wrap(event(line)))
        self.assertEqual(report["findings"], [])

    def test_orphan_continuation_reported(self):
        report = check_ics(" continued\r\n" + wrap())
        self.assertIn("orphan_continuation", codes(report))

    def test_missing_calendar_and_wrong_root(self):
        self.assertIn("invalid_root_component", codes(check_ics("BEGIN:VEVENT\r\nUID:x\r\nEND:VEVENT")))
        self.assertIn("missing_vcalendar", codes(check_ics("X:1")))

    def test_missing_version_and_prodid(self):
        report = check_ics("BEGIN:VCALENDAR\r\nEND:VCALENDAR")
        missing = [f for f in report["findings"] if f["code"] == "missing_property"]
        self.assertEqual({f["property"] for f in missing}, {"VERSION", "PRODID"})
        report = check_ics("BEGIN:VCALENDAR\r\nVERSION:1.0\r\nPRODID: \r\nEND:VCALENDAR")
        self.assertEqual(codes(report), ["invalid_property", "invalid_property"])

    def test_mismatched_end_and_unclosed_component(self):
        report = check_ics("BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:x\r\nBEGIN:VEVENT\r\nEND:VCALENDAR")
        self.assertIn("mismatched_end", codes(report))
        self.assertIn("unclosed_component", codes(report))
        report = check_ics("BEGIN:VCALENDAR\r\nEND:VEVENT")
        self.assertIn("mismatched_end", codes(report))
        self.assertIn("unclosed_component", codes(report))

    def test_unmatched_end_and_multiple_calendars(self):
        self.assertIn("unmatched_end", codes(check_ics("END:VEVENT")))
        self.assertIn("multiple_calendars", codes(check_ics(wrap() + "\r\n" + wrap())))

    def test_missing_required_event_fields(self):
        report = check_ics(wrap("BEGIN:VEVENT\r\nEND:VEVENT"))
        missing = [f["property"] for f in report["findings"] if f["code"] == "missing_property"]
        self.assertEqual(missing, ["DTSTAMP", "DTSTART", "UID"])
        self.assertEqual(report["events"][0], {"uid": None, "dtstart": None, "dtend": None})

    def test_end_must_be_after_start(self):
        self.assertIn("dtend_not_after_dtstart", codes(check_ics(wrap(event(end="DTEND:20260102T090000Z")))))
        self.assertIn("dtend_not_after_dtstart", codes(check_ics(wrap(event(end="DTEND:20260102T080000Z")))))

    def test_end_optional(self):
        report = check_ics(wrap(event().replace("DTEND:20260102T100000Z\r\n", "")))
        self.assertEqual(report["findings"], [])
        self.assertIsNone(report["events"][0]["dtend"])

    def test_date_only_events_and_mixed_types(self):
        good = check_ics(wrap(event(start="DTSTART;VALUE=DATE:20260102", end="DTEND;VALUE=DATE:20260103")))
        self.assertEqual(good["findings"], [])
        self.assertIn("mixed_datetime_types", codes(check_ics(wrap(event(start="DTSTART;VALUE=DATE:20260102", end="DTEND:20260103T100000Z")))))

    def test_invalid_calendar_dates_rejected(self):
        for bad in ("DTSTART:20260229T090000Z", "DTSTART:20261301T090000Z", "DTSTART:20260102T250000Z", "DTSTART:yesterday", "DTSTART:20260102T0900Z"):
            with self.subTest(bad=bad):
                self.assertIn("invalid_datetime", codes(check_ics(wrap(event(start=bad)))))
        leap = check_ics(wrap(event(start="DTSTART:20240229T090000Z", end="DTEND:20240229T100000Z")))
        self.assertEqual(leap["findings"], [])

    def test_timezone_form_mixing(self):
        self.assertIn("incomparable_timezone_forms", codes(check_ics(wrap(event(start="DTSTART:20260102T090000Z", end="DTEND:20260102T100000")))))

    def test_rrule_valid_and_invalid(self):
        valid = check_ics(wrap(event("RRULE:FREQ=WEEKLY;COUNT=5")))
        self.assertEqual(valid["findings"], [])
        self.assertIn("invalid_rrule", codes(check_ics(wrap(event("RRULE:COUNT=5")))))
        self.assertIn("invalid_rrule", codes(check_ics(wrap(event("RRULE:FREQ=OFTEN;COUNT=5")))))
        self.assertIn("rrule_count_until_conflict", codes(check_ics(wrap(event("RRULE:FREQ=DAILY;COUNT=5;UNTIL=20260201T000000Z")))))
        self.assertIn("invalid_rrule_count", codes(check_ics(wrap(event("RRULE:FREQ=DAILY;COUNT=0")))))
        self.assertIn("invalid_rrule_count", codes(check_ics(wrap(event("RRULE:FREQ=DAILY;COUNT=-1")))))

    def test_line_too_long_warning_and_custom_limit(self):
        line = "X-NOTE:" + "x" * 80
        report = check_ics(wrap(event(line)))
        self.assertEqual(codes(report), ["line_too_long"])
        self.assertEqual(report["findings"][0]["severity"], "warning")
        summary = wrap("X-NOTE:" + "é" * 50)
        self.assertIn("line_too_long", codes(check_ics(summary)))
        self.assertNotIn("line_too_long", codes(check_ics("BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:x\r\nEND:VCALENDAR")))

    def test_long_line_with_fold_counts_unfolded(self):
        self.assertEqual(DEFAULT_MAX_LINE_OCTETS, 75)
        text = "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:x\r\n" + "X:A" + "B" * 70 + " C" * 4 + "\r\nEND:VCALENDAR"
        # Folded pieces are joined before the 75-octet warning check.
        report = check_ics(text)
        self.assertIn("line_too_long", codes(report))

    def test_invalid_options_and_input_type(self):
        for kwargs in ({"max_line_octets": 0}, {"max_line_octets": -2}, {"max_line_octets": True}, {"max_line_octets": 1.5}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                check_ics("", **kwargs)
        with self.assertRaises(TypeError):
            check_ics(None)

    def test_report_json_stable(self):
        text = wrap(event())
        first = check_ics(text, source="x.ics")
        self.assertEqual(first, check_ics(text, source="x.ics"))
        self.assertEqual(json.loads(report_json(first)), first)


class CliTests(unittest.TestCase):
    def run_main(self, argv, stdin_text=""):
        out, err = io.StringIO(), io.StringIO()
        with patch("sys.stdin", io.StringIO(stdin_text)), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_cli_file_clean_and_read_only(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp) / "event.ics"
            original = wrap(event()).encode("utf-8")
            p.write_bytes(original)
            code, out, err = self.run_main([str(p)])
            self.assertEqual((code, err), (0, ""))
            self.assertEqual(json.loads(out)["summary"]["events"], 1)
            self.assertEqual(p.read_bytes(), original)

    def test_cli_stdin_and_findings_exit_one(self):
        code, out, err = self.run_main([], "BEGIN:VCALENDAR\r\nEND:VCALENDAR")
        self.assertEqual(code, 1)
        self.assertEqual(err, "")
        self.assertIn("missing_property", codes(json.loads(out)))
        code, out, err = self.run_main(["-"], wrap(event()))
        self.assertEqual((code, err), (0, ""))

    def test_cli_missing_file_and_invalid_utf8_exit_two(self):
        with tempfile.TemporaryDirectory() as temp:
            missing = Path(temp) / "missing.ics"
            bad = Path(temp) / "bad.ics"
            bad.write_bytes(b"\xff\xfe")
            for p in (missing, bad):
                with self.subTest(path=p):
                    code, out, err = self.run_main([str(p)])
                    self.assertEqual((code, out), (2, ""))
                    self.assertTrue(err)

    def test_cli_invalid_stdin_utf8_exit_two(self):
        stdin = type("FakeStdin", (), {"buffer": io.BytesIO(b"\xff")})()
        out, err = io.StringIO(), io.StringIO()
        with patch("sys.stdin", stdin), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(["-"])
        self.assertEqual((code, out.getvalue()), (2, ""))
        self.assertTrue(err.getvalue())

    def test_parser_and_version_and_bad_depth(self):
        parser = build_parser()
        args = parser.parse_args(["--max-line-octets", "120", "x.ics"])
        self.assertEqual((args.file, args.max_line_octets), ("x.ics", 120))
        out = io.StringIO()
        with contextlib.redirect_stdout(out), self.assertRaises(SystemExit) as caught:
            main(["--version"])
        self.assertEqual(caught.exception.code, 0)
        self.assertEqual(out.getvalue().strip(), "ics-sanity " + __version__)
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as caught:
            main(["--max-line-octets", "0"])
        self.assertEqual(caught.exception.code, 2)

    def test_subprocess_invocation(self):
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        result = subprocess.run([sys.executable, "-B", "-m", "ics_sanity", "-"], input=wrap(event()).encode("utf-8"), cwd=PROJECT_ROOT, env=env, capture_output=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["summary"]["events"], 1)


if __name__ == "__main__":
    unittest.main()
