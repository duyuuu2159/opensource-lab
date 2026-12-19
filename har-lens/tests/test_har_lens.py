"""Unit and end-to-end tests for har-lens."""
from __future__ import annotations

import contextlib
import copy
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from har_lens import HarLensError, analyze_har, parse_har, percentile, render_report, sanitize_url
from har_lens.__main__ import main

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def entry(url="https://example.test/a", method="GET", status=200, time=12.5, size=64):
    return {
        "startedDateTime": "2026-01-01T00:00:00Z",
        "time": time,
        "request": {"method": method, "url": url},
        "response": {"status": status, "_transferSize": size},
    }


def har(entries=None, pages=None):
    return {"log": {"version": "1.2", "pages": [] if pages is None else pages, "entries": entries or [], "creator": {"name": "fixture", "version": "1"}}}


class HarInputTests(unittest.TestCase):
    def test_parse_bytes_and_bom(self):
        self.assertEqual(parse_har(b"\xef\xbb\xbf{\"log\":{}}"), {"log": {}})

    def test_parse_rejects_non_utf8_and_nonobject(self):
        for payload in (b"\xff", "[]", "null", "not json"):
            with self.subTest(payload=payload), self.assertRaises(HarLensError):
                parse_har(payload)

    def test_duplicate_keys_and_nonfinite_numbers_rejected(self):
        for payload in ('{"a":1,"a":2}', '{"a":NaN}', '{"a":Infinity}'):
            with self.subTest(payload=payload), self.assertRaises(HarLensError):
                parse_har(payload)

    def test_requires_object_log_and_arrays(self):
        for value in ({}, {"log": []}, {"log": {"version": "1.2"}},
                      {"log": {"version": "1.2", "entries": {}}},
                      {"log": {"version": "1.2", "entries": [], "pages": [1]}}):
            with self.subTest(value=value), self.assertRaises(HarLensError):
                analyze_har(value)

    def test_unsupported_version_and_missing_version(self):
        for version in ("1.1", None, 12):
            value = har()
            value["log"]["version"] = version
            with self.assertRaises(HarLensError):
                analyze_har(value)


class AggregateTests(unittest.TestCase):
    def test_empty_har_is_valid_with_null_percentiles(self):
        report = analyze_har(har())
        self.assertEqual(report["top_requests"], [])
        self.assertEqual(report["summary"]["entries"], 0)
        self.assertEqual(report["summary"]["duration_ms"], {"p50": None, "p95": None})
        self.assertEqual(report["summary"]["transfer_size_bytes"], 0)
        self.assertEqual(report["summary"]["failed_status_count"], 0)

    def test_counts_methods_statuses_hosts_and_failed(self):
        entries = [
            entry(url="https://alpha.test/a", method="get", status=200, time=10, size=5),
            entry(url="https://alpha.test/a", method="POST", status=302, time=20, size=7),
            entry(url="https://beta.test/b", method="GET", status=404, time=30, size=11),
            entry(url="https://beta.test/c", method="HEAD", status=503, time=40, size=13),
            entry(url="https://beta.test/d", method="OPTIONS", status=0, time=50, size=17),
            entry(url="https://beta.test/e", method="get", status=101, time=60, size=19),
            entry(url="https://beta.test/f", method="GET", status=302, time=70, size=23),
        ]
        s = analyze_har(har(entries))["summary"]
        self.assertEqual(s["entries"], 7)
        self.assertEqual(s["methods"], {"GET": 4, "HEAD": 1, "OPTIONS": 1, "POST": 1})
        self.assertEqual(s["hosts"], {"alpha.test": 2, "beta.test": 5})
        self.assertEqual(s["status_categories"], {"success": 1, "redirect": 2, "client_error": 1, "server_error": 1, "informational": 1, "other": 0})
        self.assertEqual(s["failed_status_count"], 3)
        self.assertEqual(s["transfer_size_bytes"], 95)

    def test_interpolated_percentiles(self):
        self.assertIsNone(percentile([], 0.5))
        self.assertEqual(percentile([7], 0.5), 7)
        self.assertEqual(percentile([4, 1, 3, 2], 0.5), 2.5)
        self.assertAlmostEqual(percentile([4, 1, 3, 2], 0.95), 3.85)
        with self.assertRaises(ValueError):
            percentile([1], 1.1)

    def test_slowest_order_limit_and_tie_uses_input_index(self):
        entries = [entry(url=f"https://x.test/{i}", time=t) for i, t in enumerate([30, 90, 30, 70])]
        report = analyze_har(har(entries), top=3)
        self.assertEqual([(x["entry_index"], x["duration_ms"]) for x in report["top_requests"]], [(1, 90.0), (3, 70.0), (0, 30.0)])
        self.assertEqual(len(analyze_har(har(entries), top=0)["top_requests"]), 0)
        with self.assertRaises(HarLensError):
            analyze_har(har(), top=-1)

    def test_body_size_fallback_and_invalid_transfer_sizes(self):
        value = har([entry()])
        del value["log"]["entries"][0]["response"]["_transferSize"]
        value["log"]["entries"][0]["response"]["bodySize"] = 123
        self.assertEqual(analyze_har(value)["summary"]["transfer_size_bytes"], 123)
        for size in (-1, True, "9", 1.5, None):
            value = har([entry(size=size)])
            with self.subTest(size=size), self.assertRaises(HarLensError):
                analyze_har(value)

    def test_invalid_entry_fields_raise_without_value_in_message(self):
        bad_fields = [
            {"time": "SECRET_TIME"}, {"time": -1}, {"time": True},
            {"request": []}, {"response": []}, {"request": {"method": "GET", "url": ""}},
            {"response": {"status": "SECRET_STATUS", "_transferSize": 1}},
            {"response": {"status": 999, "_transferSize": 1}},
        ]
        for override in bad_fields:
            value = har([entry()])
            value["log"]["entries"][0].update(override)
            with self.subTest(override=override), self.assertRaises(HarLensError) as caught:
                analyze_har(value)
            self.assertNotIn("SECRET", str(caught.exception))


class PrivacyTests(unittest.TestCase):
    def test_credentials_query_and_fragment_removed(self):
        secret = "SENTINEL_QUERY_VALUE"
        raw = f"https://user:SENTINEL_PASSWORD@Example.Test:8443/a/路径?b=2&token={secret}&a=1#SENTINEL_FRAGMENT"
        safe, host = sanitize_url(raw)
        self.assertEqual(safe, "https://example.test/a/路径")
        self.assertEqual(host, "example.test")
        names_url, _ = sanitize_url(raw, include_query_names=True)
        self.assertEqual(names_url, "https://example.test/a/路径?a&b&token")
        for forbidden in ("SENTINEL", "user", "8443", "a=1", "b=2"):
            self.assertNotIn(forbidden, safe + names_url)

    def test_ipv6_and_missing_path(self):
        self.assertEqual(sanitize_url("https://[2001:db8::1]:443")[0], "https://[2001:db8::1]/")

    def test_bare_query_token_is_not_emitted_as_name(self):
        self.assertEqual(sanitize_url("https://x.test/p?OPAQUESECRET", True)[0], "https://x.test/p")

    def test_relative_or_empty_url_rejected(self):
        for url in ("/relative", "", "https:///missing-host", None):
            with self.subTest(url=url), self.assertRaises(HarLensError):
                sanitize_url(url)

    def test_report_never_contains_secrets_from_capture(self):
        markers = ["COOKIE_MARKER", "AUTH_MARKER", "POST_MARKER", "BODY_MARKER", "QUERY_MARKER", "FRAGMENT_MARKER", "USER_MARKER", "PASSWORD_MARKER"]
        value = har([entry(url=f"https://USER_MARKER:PASSWORD_MARKER@safe.test/p?token=QUERY_MARKER#FRAGMENT_MARKER")])
        e = value["log"]["entries"][0]
        e["request"].update({
            "headers": [{"name": "Authorization", "value": "AUTH_MARKER"}],
            "cookies": [{"name": "sid", "value": "COOKIE_MARKER"}],
            "postData": {"text": "POST_MARKER"},
        })
        e["response"].update({
            "headers": [{"name": "Set-Cookie", "value": "COOKIE_MARKER"}],
            "cookies": [{"name": "sid", "value": "COOKIE_MARKER"}],
            "content": {"text": "BODY_MARKER"},
        })
        output = render_report(analyze_har(value))
        for marker in markers:
            self.assertNotIn(marker, output)

    def test_query_names_are_sorted_and_repeated_preserved(self):
        value = har([entry(url="https://x.test/p?z=Hidden&a=Hidden&a=Other")])
        report = analyze_har(value, include_query_names=True)
        self.assertEqual(report["top_requests"][0]["url"], "https://x.test/p?a&a&z")
        self.assertEqual(analyze_har(value)["top_requests"][0]["url"], "https://x.test/p")

    def test_sensitive_keys_are_ignored_even_when_wrong_type(self):
        value = har([entry()])
        value["log"]["entries"][0]["request"]["headers"] = "SECRET"
        value["log"]["entries"][0]["response"]["content"] = {"text": "SECRET"}
        self.assertNotIn("SECRET", render_report(analyze_har(value)))


class CliTests(unittest.TestCase):
    def run_cli(self, *args, input_bytes=None):
        return subprocess.run([sys.executable, "-B", "-m", "har_lens", *args], cwd=PROJECT_ROOT, input=input_bytes, capture_output=True, check=False)

    def test_file_cli_outputs_stable_unicode_json(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "capture.har"
            payload = har([entry("https://例子.test/文档?token=SECRET#part", method="get", time=33.5, size=8)])
            path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            before = path.read_bytes()
            p = self.run_cli(str(path), "--top", "1")
            self.assertEqual(path.read_bytes(), before)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout)["top_requests"][0]["url"], "https://例子.test/文档")
        self.assertIn("例子".encode("utf-8"), p.stdout)
        self.assertNotIn(b"SECRET", p.stdout)
        self.assertEqual(p.stdout, render_report(json.loads(p.stdout)).encode("utf-8"))

    def test_stdin_cli_and_slowest_alias(self):
        payload = json.dumps(har([entry(time=1), entry(time=2)])).encode()
        p = self.run_cli("--slowest", "1", "-", input_bytes=payload)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(len(json.loads(p.stdout)["top_requests"]), 1)
        self.assertEqual(json.loads(p.stdout)["top_requests"][0]["duration_ms"], 2.0)

    def test_missing_or_invalid_json_exit_two_with_no_stdout(self):
        with tempfile.TemporaryDirectory() as temp:
            bad = Path(temp) / "bad.har"
            bad.write_text('{"log":{"entries":[null]}}', encoding="utf-8")
            missing = Path(temp) / "does-not-exist.har"
            for path in (bad, missing):
                with self.subTest(path=path):
                    p = self.run_cli(str(path))
                    self.assertEqual(p.returncode, 2)
                    self.assertEqual(p.stdout, b"")
                    self.assertTrue(p.stderr)
            p = self.run_cli("-", input_bytes=b"not json")
            self.assertEqual((p.returncode, p.stdout), (2, b""))

    def test_partial_bad_entry_never_emits_partial_json(self):
        payload = har([entry(), entry()])
        payload["log"]["entries"][1]["response"]["status"] = "bad"
        p = self.run_cli("-", input_bytes=json.dumps(payload).encode())
        self.assertEqual(p.returncode, 2)
        self.assertEqual(p.stdout, b"")
        self.assertIn(b"entry 1", p.stderr)

    def test_main_handles_in_memory_streams(self):
        output, error = io.StringIO(), io.StringIO()
        payload = json.dumps(har())
        with patch("sys.stdin", io.StringIO(payload)), contextlib.redirect_stdout(output), contextlib.redirect_stderr(error):
            status = main(["-", "--top", "0"])
        self.assertEqual(status, 0)
        self.assertEqual(json.loads(output.getvalue())["summary"]["entries"], 0)

    def test_invalid_top_arguments_fail_parser(self):
        for argv in (["--top", "-1", "-"], ["--top", "abc", "-"]):
            p = self.run_cli(*argv, input_bytes=b"{}")
            self.assertEqual(p.returncode, 2)
            self.assertEqual(p.stdout, b"")


if __name__ == "__main__":
    unittest.main()
