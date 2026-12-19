"""Cron parsing, calendar projection, and CLI tests."""
import contextlib
import io
import json
from datetime import datetime, timedelta, timezone
import unittest
from cronoscope import (CronError, CronSyntaxError, CronSearchError, TimezoneError,
    parse_expression, explain_expression, next_occurrences, next_schedule,
    parse_fixed_offset, format_offset)
from cronoscope.__main__ import main

class ParseTests(unittest.TestCase):
    def test_wildcards_expand_to_full_fields(self):
        p = parse_expression("* * * * *")
        self.assertEqual(len(p.minute.values), 60)
        self.assertEqual(len(p.hour.values), 24)
        self.assertEqual(len(p.day_of_month.values), 31)
        self.assertEqual(len(p.month.values), 12)
        self.assertEqual(p.day_of_week.values, tuple(range(7)))

    def test_lists_ranges_and_steps(self):
        p = parse_expression("0,15,30,45 8-10/2 * * *")
        self.assertEqual(p.minute.values, (0,15,30,45))
        self.assertEqual(p.hour.values, (8,10))

    def test_star_slash_step_stays_in_domain(self):
        self.assertEqual(parse_expression("*/20 * * * *").minute.values, (0,20,40))
        self.assertEqual(parse_expression("*/7 * * * *").minute.values, tuple(range(0,60,7)))
        self.assertEqual(parse_expression("* * * * */2").day_of_week.values, (0,2,4,6))

    def test_bare_value_with_step_runs_to_domain_end(self):
        self.assertEqual(parse_expression("5/15 * * * *").minute.values, (5,20,35,50))

    def test_named_months_and_weekdays(self):
        p = parse_expression("0 9 * JAN-MAR mon-fri")
        self.assertEqual(p.month.values, (1,2,3))
        self.assertEqual(p.day_of_week.values, (1,2,3,4,5))

    def test_sunday_zero_and_seven_are_equivalent(self):
        self.assertEqual(parse_expression("0 0 * * 7").day_of_week.values, (0,))
        self.assertEqual(parse_expression("0 0 * * 0,7").day_of_week.values, (0,))

    def test_invalid_fields_are_rejected(self):
        for expression in ("", "* * * *", "* * * * * *", "60 * * * *", "* 24 * * *",
                           "* * 0 * *", "* * 32 * *", "* * * 13 *", "* * * * 8",
                           "*/0 * * * *", "*/60 * * * *", "5-2 * * * *", "5,,6 * * * *",
                           "1/2/3 * * * *", "@daily", "1--2 * * * *", "FOO * * * *"):
            with self.subTest(expression=expression), self.assertRaises(CronSyntaxError):
                parse_expression(expression)

    def test_explain_is_stable_and_json_ready(self):
        first = explain_expression("0 9 * jan mon-fri")
        self.assertEqual(first, explain_expression("0 9 * jan mon-fri"))
        self.assertEqual(first["fields"]["month"]["values"], [1])
        self.assertIn("day of week", first["fields"]["day_of_week"]["description"])
        self.assertEqual(json.loads(json.dumps(first, sort_keys=True)), first)

class OffsetTests(unittest.TestCase):
    def test_offsets_roundtrip(self):
        for text in ("+08:00", "-05:30", "+14:00", "-12:00", "+00:00"):
            self.assertEqual(format_offset(parse_fixed_offset(text)), text)

    def test_invalid_offsets_are_rejected(self):
        for text in ("08:00", "+8:00", "+14:01", "-12:30", "+05:60", "Asia/Taipei", ""):
            with self.subTest(text=text), self.assertRaises(TimezoneError):
                parse_fixed_offset(text)

class NextRunTests(unittest.TestCase):
    def test_every_minute_is_strictly_after_start(self):
        result = next_occurrences("* * * * *", "2026-01-01T09:00", count=3)
        self.assertEqual([x.isoformat() for x in result], ["2026-01-01T09:01:00+08:00", "2026-01-01T09:02:00+08:00", "2026-01-01T09:03:00+08:00"])

    def test_every_minute_after_seconds_skips_current_minute(self):
        start = datetime(2026,1,1,9,0,30,tzinfo=timezone(timedelta(hours=8)))
        result = next_occurrences("* * * * *", start, count=1)
        self.assertEqual(result[0].strftime("%H:%M"), "09:01")

    def test_month_end_rolls_to_next_month(self):
        result = next_occurrences("0 0 * * *", "2026-01-31T23:59", count=2)
        self.assertEqual([x.strftime("%Y-%m-%dT%H:%M") for x in result], ["2026-02-01T00:00", "2026-02-02T00:00"])

    def test_leap_day_found_only_in_leap_year(self):
        result = next_occurrences("0 0 29 2 *", "2024-02-29T00:00", count=1)
        self.assertEqual(result[0].isoformat(), "2028-02-29T00:00:00+08:00")

    def test_jan1_2025_tuesday_schedule(self):
        result = next_occurrences("0 9 * * 2", "2025-01-01T00:00", count=3)
        self.assertEqual([x.strftime("%Y-%m-%d") for x in result], ["2025-01-07", "2025-01-14", "2025-01-21"])

    def test_day_or_semantics_when_both_restricted(self):
        result = next_occurrences("0 0 13 * 5", "2025-01-01T00:00", count=4)
        self.assertEqual([x.strftime("%Y-%m-%d") for x in result], ["2025-01-03", "2025-01-10", "2025-01-13", "2025-01-17"])

    def test_star_prefixed_day_uses_and_semantics(self):
        result = next_occurrences("0 0 */2 * 5", "2025-01-01T00:00", count=3)
        self.assertEqual([x.strftime("%Y-%m-%d") for x in result], ["2025-01-03", "2025-01-17", "2025-01-31"])

    def test_explicit_offset_converts_and_returns_requested_zone(self):
        result = next_occurrences("0 9 * * *", "2025-01-01T00:30:00+00:00", count=1, timezone="+08:00")
        self.assertEqual(result[0].isoformat(), "2025-01-01T09:00:00+08:00")

    def test_timezone_changes_day_boundary(self):
        result = next_occurrences("0 0 * * *", "2025-01-01T23:00", count=1, timezone="+00:00")
        self.assertEqual(result[0].isoformat(), "2025-01-02T00:00:00+00:00")

    def test_impossible_date_is_search_error(self):
        with self.assertRaises(CronSearchError):
            next_occurrences("0 0 31 2 *", "2025-01-01T00:00", count=1, horizon_years=5)

    def test_insufficient_occurrences_in_horizon(self):
        with self.assertRaises(CronSearchError):
            next_occurrences("0 0 29 2 *", "2024-03-01T00:00", count=2, horizon_years=1)

    def test_bad_start_and_count_and_horizon(self):
        for start in ("", "2025-13-01T00:00", "2025-01-01 09:00", "tomorrow"):
            with self.subTest(start=start), self.assertRaises(CronError):
                next_schedule("* * * * *", start)
        for count in (0, -1, True, 10001, "2"):
            with self.subTest(count=count), self.assertRaises(CronError):
                next_schedule("* * * * *", "2025-01-01T00:00", count=count)
        for horizon in (0, 101, True):
            with self.subTest(horizon=horizon), self.assertRaises(CronError):
                next_schedule("* * * * *", "2025-01-01T00:00", horizon_years=horizon)

    def test_schedule_metadata_and_count(self):
        report = next_schedule("*/15 9 * * *", "2025-01-01T09:00", count=2)
        self.assertEqual(report["count"], 2)
        self.assertEqual(report["timezone"], "+08:00")
        self.assertEqual(report["normalized"], "*/15 9 * * *")

class CliTests(unittest.TestCase):
    def run_cli(self, *argv):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = main(list(argv))
        return code, stdout.getvalue(), stderr.getvalue()

    def test_validate_cli(self):
        code, out, err = self.run_cli("validate", "*/10 9-17 * * MON-FRI")
        self.assertEqual((code, err), (0, ""))
        self.assertTrue(json.loads(out)["valid"])

    def test_explain_cli(self):
        code, out, err = self.run_cli("explain", "0 0 1 JAN *")
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["fields"]["month"]["values"], [1])

    def test_next_cli_outputs_iso_dates(self):
        code, out, err = self.run_cli("next", "0 9 * * *", "--from", "2025-01-01T10:00", "--count", "2", "--timezone", "+08:00")
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["occurrences"], ["2025-01-02T09:00:00+08:00", "2025-01-03T09:00:00+08:00"])

    def test_invalid_cli_expressions_and_args_exit_two(self):
        for args in (("validate", "bad"), ("next", "* * * * *", "--from", "bad"), ("next", "* * * * *", "--timezone", "UTC"), ("next", "* * * * *", "--count", "0"), ("next", "0 0 31 2 *", "--from", "2025-01-01T00:00")):
            with self.subTest(args=args):
                code, out, err = self.run_cli(*args)
                self.assertEqual((code, out), (2, ""))
                self.assertIn("cronoscope:", err)

if __name__ == "__main__":
    unittest.main()
