"""CLI tests: run the real module in a subprocess, without network access."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FIELDS = [
    "input_index",
    "normalized_url",
    "removed_params",
    "had_credentials",
    "had_fragment",
    "changed",
    "query_count",
]


def run_cli(args, *, stdin=None, cwd=None):
    """Invoke ``python -m urlcanon`` with an isolated environment."""
    env = dict(os.environ)
    env["PYTHONPATH"] = str(PROJECT_ROOT)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env.pop("PYTHONUTF8", None)
    return subprocess.run(
        [sys.executable, "-m", "urlcanon", *args],
        input=stdin,
        cwd=str(PROJECT_ROOT if cwd is None else cwd),
        env=env,
        capture_output=True,
        timeout=60,
    )


class PositionalCliTests(unittest.TestCase):
    def test_single_url_emits_a_json_array_of_one_result(self):
        proc = run_cli(["HTTPS://Example.COM:443/a?b=2&utm_source=x&a=1#top"])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stderr, b"")
        results = json.loads(proc.stdout.decode("utf-8"))
        self.assertEqual(len(results), 1)
        self.assertEqual(list(results[0]), FIELDS)
        self.assertEqual(
            results[0],
            {
                "input_index": 0,
                "normalized_url": "https://example.com/a?a=1&b=2",
                "removed_params": ["utm_source"],
                "had_credentials": False,
                "had_fragment": True,
                "changed": True,
                "query_count": 2,
            },
        )
        # One compact result object per line, bracketed by [ and ].
        expected_line = (
            '{"input_index":0,"normalized_url":"https://example.com/a?a=1&b=2",'
            '"removed_params":["utm_source"],"had_credentials":false,'
            '"had_fragment":true,"changed":true,"query_count":2}'
        )
        self.assertEqual(proc.stdout.decode("utf-8").splitlines(), ["[", expected_line, "]"])

    def test_multiple_positional_urls_keep_order_and_indexes(self):
        proc = run_cli(["https://a.example/x", "HTTP://B.EXAMPLE:80/?b=2&a=1", "https://a.example/x"])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        results = json.loads(proc.stdout)
        self.assertEqual([r["input_index"] for r in results], [0, 1, 2])
        self.assertEqual([r["normalized_url"] for r in results], [
            "https://a.example/x", "http://b.example/?a=1&b=2", "https://a.example/x",
        ])
        self.assertEqual([r["changed"] for r in results], [False, True, False])

    def test_thorough_single_result_with_credentials_and_options(self):
        url = "https://alice:s3cret@EXAMPLE.com:443/p?z=1&utm_source=news&session=abc&a=2&ref=home&a=3#frag"
        proc = run_cli([url])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        result = json.loads(proc.stdout)[0]
        self.assertEqual(result["normalized_url"], "https://example.com/p?a=2&a=3&session=abc&z=1")
        self.assertEqual(result["removed_params"], ["utm_source", "ref"])
        self.assertTrue(result["had_credentials"])
        self.assertTrue(result["had_fragment"])
        self.assertTrue(result["changed"])
        self.assertEqual(result["query_count"], 4)
        self.assertNotIn(b"alice", proc.stdout)
        self.assertNotIn(b"s3cret", proc.stdout)
        self.assertNotIn(b"news", proc.stdout)
        self.assertNotIn(b"home", proc.stdout)

    def test_keep_userinfo_and_keep_tracking_flags(self):
        url = "https://alice:pw@Example.com:443/?utm_source=x&ref=y&fbclid=z&gclid=g&mc_eid=e&mc_cid=c&k=1#f"
        plain = run_cli([url])
        self.assertEqual(json.loads(plain.stdout)[0]["normalized_url"], "https://example.com/?k=1")
        kept = run_cli(["--keep-userinfo", "--keep-tracking", url])
        self.assertEqual(kept.returncode, 0, kept.stderr)
        result = json.loads(kept.stdout)[0]
        self.assertEqual(
            result["normalized_url"],
            "https://alice:pw@example.com/?fbclid=z&gclid=g&k=1&mc_cid=c&mc_eid=e&ref=y&utm_source=x",
        )
        self.assertEqual(result["removed_params"], [])
        self.assertEqual(result["query_count"], 7)
        self.assertTrue(result["had_credentials"])
        self.assertTrue(result["had_fragment"])
        # The credential is gone but still reported when only tracking is kept.
        tracking_only = run_cli(["--keep-tracking", url])
        self.assertEqual(tracking_only.returncode, 0, tracking_only.stderr)
        removed = json.loads(tracking_only.stdout)[0]
        self.assertEqual(removed["normalized_url"], "https://example.com/?fbclid=z&gclid=g&k=1&mc_cid=c&mc_eid=e&ref=y&utm_source=x")
        self.assertTrue(removed["had_credentials"])
        self.assertNotIn(b"pw@", tracking_only.stdout)
        self.assertNotIn(b"alice", tracking_only.stdout)

    def test_repeatable_strip_and_keep_flags_with_exception_precedence(self):
        url = "https://example.com/?token=t&session=s&utm_source=u&ref=r&fbclid=f&ok=1"
        proc = run_cli([
            "--strip", "token", "--strip", "session", "--strip", "ref",
            "--keep", "ref", "--keep", "utm_source", "--keep", "fbclid",
            url,
        ])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        result = json.loads(proc.stdout)[0]
        self.assertEqual(result["normalized_url"], "https://example.com/?fbclid=f&ok=1&ref=r&utm_source=u")
        self.assertEqual(result["removed_params"], ["token", "session"])
        self.assertEqual(result["query_count"], 4)
        stripped = json.loads(run_cli(["--keep-tracking", "--strip", "ref", "--strip", "session", url]).stdout)[0]
        self.assertEqual(stripped["normalized_url"], "https://example.com/?fbclid=f&ok=1&token=t&utm_source=u")
        self.assertEqual(stripped["removed_params"], ["session", "ref"])

    def test_keep_tracking_alone_does_not_prevent_default_removal_of_unknown_params(self):
        proc = run_cli(["--keep-tracking", "https://example.com/?gclid=1&a=2"])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(json.loads(proc.stdout)[0]["normalized_url"], "https://example.com/?a=2&gclid=1")


class InputModeTests(unittest.TestCase):
    def test_reads_urls_from_utf8_file_without_modifying_it(self):
        original = (
            "https://user:pw@EXAMPLE.com:443/a?b=2&utm_source=x&a=1#frag\n"
            "http://[::1]:80/?z=1&a=2\n"
            "https://example.com/already-canonical"
        ).encode("utf-8")
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "urls.txt"
            path.write_bytes(original)
            before = path.stat()
            proc = run_cli(["--file", str(path)], cwd=temp_dir)
            after = path.stat()
            self.assertEqual(proc.returncode, 0, proc.stderr)
            results = json.loads(proc.stdout.decode("utf-8"))
            self.assertEqual([r["input_index"] for r in results], [0, 1, 2])
            self.assertEqual([r["normalized_url"] for r in results], [
                "https://example.com/a?a=1&b=2", "http://[::1]/?a=2&z=1", "https://example.com/already-canonical",
            ])
            self.assertEqual(results[0]["removed_params"], ["utm_source"])
            self.assertTrue(results[0]["had_credentials"])
            self.assertEqual(results[1]["removed_params"], [])
            self.assertFalse(results[2]["changed"])
            self.assertEqual(path.read_bytes(), original)
            self.assertEqual(after.st_size, before.st_size)
            self.assertEqual(after.st_mtime_ns, before.st_mtime_ns)
            self.assertEqual(sorted(p.name for p in Path(temp_dir).iterdir()), ["urls.txt"])

    def test_file_mode_handles_crlf_and_ignores_no_urls_in_file(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "crlf.txt"
            path.write_bytes(b"https://EXAMPLE.com:443/?utm_source=x&a=1\r\nhttps://example.com/\r\n")
            proc = run_cli(["--file", str(path), "--strip", "a", "--keep", "a"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            results = json.loads(proc.stdout)
            self.assertEqual(results[0]["normalized_url"], "https://example.com/?a=1")
            self.assertEqual(results[0]["removed_params"], ["utm_source"])
            self.assertTrue(results[0]["changed"])
            self.assertEqual(results[1]["input_index"], 1)
            self.assertEqual(results[1]["removed_params"], [])

    def test_plain_stdin_via_dash_positional_and_file_dash(self):
        payload = b"https://EXAMPLE.com/?b=2&a=1\nhttps://example.com/x?utm_source=news&utm_medium=mail\n"
        for args in (["-"], ["--file", "-"], ["--strip", "utm_medium", "--keep", "utm_source", "-"]):
            with self.subTest(args=args):
                proc = run_cli(args, stdin=payload)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                results = json.loads(proc.stdout)
                self.assertEqual(len(results), 2)
                self.assertEqual(results[0]["normalized_url"], "https://example.com/?a=1&b=2")
                keeps_source = "utm_source" in args
                self.assertEqual(results[1]["normalized_url"], "https://example.com/x?utm_source=news" if keeps_source else "https://example.com/x")
                self.assertEqual(results[1]["removed_params"], ["utm_medium"] if keeps_source else ["utm_source", "utm_medium"])

    def test_empty_plain_stdin_yields_empty_array(self):
        for args in (["-"], ["--file", "-"]):
            proc = run_cli(args, stdin=b"")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(json.loads(proc.stdout), [])
            self.assertEqual(proc.stdout, b"[]\n")

    def test_double_dash_allows_url_lookalike_as_positional(self):
        proc = run_cli(["--", "-https://example.com/"])
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(proc.stdout, b"")
        proc = run_cli(["--file", "-"], stdin=b"https://example.com/\n")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        proc = run_cli(["--file", "-", "-"], stdin=b"")
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(proc.stdout, b"")


class BatchCliTests(unittest.TestCase):
    def test_batch_reads_line_delimited_json_from_stdin(self):
        lines = [
            json.dumps({"url": "https://user:pw@EXAMPLE.com:443/p?b=2&utm_source=x&a=1#f"}),
            json.dumps({"url": "https://example.com/clean"}),
            json.dumps({"url": "https://example.com/?b=2&a=1"}),
        ]
        proc = run_cli(["--batch", "-"], stdin=("\n".join(lines) + "\n").encode("utf-8"))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stderr, b"")
        out_lines = proc.stdout.decode("utf-8").splitlines()
        self.assertEqual(len(out_lines), 3)
        self.assertFalse(out_lines[0].startswith("["))
        results = [json.loads(line) for line in out_lines]
        self.assertTrue(all(list(r) == FIELDS for r in results))
        self.assertEqual([r["input_index"] for r in results], [0, 1, 2])
        self.assertEqual(results[0]["normalized_url"], "https://example.com/p?a=1&b=2")
        self.assertEqual(results[0]["removed_params"], ["utm_source"])
        self.assertTrue(results[0]["had_credentials"])
        self.assertTrue(results[0]["had_fragment"])
        self.assertEqual(results[1]["normalized_url"], "https://example.com/clean")
        self.assertFalse(results[1]["changed"])
        self.assertEqual(results[2]["normalized_url"], "https://example.com/?a=1&b=2")
        self.assertNotIn(b"pw", proc.stdout)

    def test_batch_reuses_objects_emitted_by_normal_mode(self):
        normal = run_cli(["https://EXAMPLE.com:443/?b=2&a=1&ref=r", "https://example.com/?x=1"])
        self.assertEqual(normal.returncode, 0, normal.stderr)
        records = json.loads(normal.stdout)
        payload = b"".join(json.dumps({"url": record["normalized_url"]}).encode("ascii") + b"\n" for record in records)
        second = run_cli(["--batch", "-"], stdin=payload)
        self.assertEqual(second.returncode, 0, second.stderr)
        results = [json.loads(line) for line in second.stdout.splitlines()]
        self.assertEqual([r["normalized_url"] for r in results], [r["normalized_url"] for r in records])
        self.assertTrue(all(r["changed"] is False and r["removed_params"] == [] for r in results))
        self.assertEqual([r["input_index"] for r in results], [0, 1])

    def test_batch_accepts_file_and_crlf_and_flags(self):
        records = [
            {"url": "https://EXAMPLE.com:443/?b=2&session=s&a=1#frag"},
            {"url": "https://example.com/?utm_source=x&a=1"},
        ]
        payload = "\r\n".join(json.dumps(record) for record in records) + "\r\n"
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "input.jsonl"
            path.write_bytes(payload.encode("utf-8"))
            before = (path.read_bytes(), path.stat().st_mtime_ns)
            proc = run_cli(["--batch", "--file", str(path), "--strip", "session", "--keep-tracking"], cwd=temp_dir)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            results = [json.loads(line) for line in proc.stdout.splitlines()]
            self.assertEqual([r["normalized_url"] for r in results], [
                "https://example.com/?a=1&b=2", "https://example.com/?a=1&utm_source=x",
            ])
            self.assertEqual(results[0]["removed_params"], ["session"])
            self.assertEqual(results[0]["input_index"], 0)
            self.assertEqual(results[1]["removed_params"], [])
            self.assertEqual(results[1]["input_index"], 1)
            self.assertEqual((path.read_bytes(), path.stat().st_mtime_ns), before)
            self.assertEqual(sorted(p.name for p in Path(temp_dir).iterdir()), ["input.jsonl"])

    def test_empty_batch_is_an_empty_success(self):
        for args in (["--batch", "-"], ["--batch", "--file", "-"]):
            proc = run_cli(args, stdin=b"")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(proc.stdout, b"")
            self.assertEqual(proc.stderr, b"")

    def test_invalid_batch_records_exit_2_with_no_partial_output(self):
        good = json.dumps({"url": "https://example.com/?utm_source=x"})
        bad_lines = [
            "",
            "https://example.com/",
            "not json",
            "{",
            "[]",
            "null",
            '"https://example.com/"',
            "{}",
            json.dumps({"url": 123}),
            json.dumps({"url": None}),
            json.dumps({"url": ["https://example.com/"]}),
            json.dumps({"url": "https://example.com/", "extra": 1}),
            json.dumps({"url": "https://example.com/", "input_index": 0}),
            json.dumps({"link": "https://example.com/"}),
            json.dumps({"url": "https://example.com/a b"}),
            json.dumps({"url": ""}),
            json.dumps({"url": {"nested": "https://example.com/"}}),
            "{\"url\":\"https://example.com/\",\"url\":\"https://example.com/?a=1\"}",
            '{"url":"https://example.com/"} trailing',
        ]
        for bad in bad_lines:
            payload = (good + "\n" + bad + "\n" + good + "\n").encode("utf-8")
            with self.subTest(bad=bad):
                proc = run_cli(["--batch", "-"], stdin=payload)
                self.assertEqual(proc.returncode, 2, proc.stdout)
                self.assertEqual(proc.stdout, b"")
                self.assertTrue(proc.stderr.startswith(b"urlcanon: error: line 2:"), proc.stderr)
        # Multiline JSON is not one record per line.
        pretty = json.dumps({"url": "https://example.com/"}, indent=2).encode("utf-8") + b"\n"
        proc = run_cli(["--batch", "-"], stdin=pretty)
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(proc.stdout, b"")
        self.assertIn(b"line 1:", proc.stderr)

    def test_invalid_url_in_batch_reports_record_number_without_url(self):
        payload = (
            '{"url":"https://example.com/?a=1"}\n'
            '{"url":"https://alice:TOPSECRET@example.com/?api_key=ALSO-SECRET#bad frag"}\n'
            '{"url":"https://example.com/?b=2"}\n'
        ).encode("utf-8")
        proc = run_cli(["--batch", "-"], stdin=payload)
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(proc.stdout, b"")
        self.assertTrue(proc.stderr.startswith(b"urlcanon: error: line 2:"), proc.stderr)
        self.assertNotIn(b"TOPSECRET", proc.stderr)
        self.assertNotIn(b"ALSO-SECRET", proc.stderr)
        self.assertNotIn(b"alice", proc.stderr)
        self.assertNotIn(b"https://", proc.stderr)

    def test_batch_requires_stdin_or_file_input(self):
        for args in (["--batch", "https://example.com/"], ["--batch"]):
            with self.subTest(args=args):
                proc = run_cli(args, stdin=b'{"url":"https://example.com/"}\n')
                self.assertEqual(proc.returncode, 2)
                self.assertEqual(proc.stdout, b"")
                self.assertTrue(proc.stderr)


class ErrorAndStatusTests(unittest.TestCase):
    def test_invalid_positional_url_exits_2_with_empty_stdout(self):
        cases = (
            "not-a-url",
            "example.com/no-scheme",
            "https://example.com:99999/",
            "https://[::1/",
            "https://example.com/%ZZ",
            "https://example.com/a b",
            "mailto:alice@example.com",
        )
        for bad in cases:
            with self.subTest(bad=bad):
                proc = run_cli([bad])
                self.assertEqual(proc.returncode, 2)
                self.assertEqual(proc.stdout, b"")
                self.assertTrue(proc.stderr.startswith(b"urlcanon: error:"), proc.stderr)

    def test_mixed_valid_and_invalid_positional_urls_emit_nothing(self):
        proc = run_cli([
            "https://example.com/?utm_source=SECRET-ONE#frag",
            "https://example.com/second?b=2&a=1",
            "https://alice:hunter2@example.com/?api_key=SECRET-TWO#bad frag",
            "https://example.com/third",
        ])
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(proc.stdout, b"")
        for secret in (b"SECRET-ONE", b"SECRET-TWO", b"hunter2", b"alice", b"second", b"https://"):
            self.assertNotIn(secret, proc.stderr)
        self.assertTrue(proc.stderr.startswith(b"urlcanon: error:"), proc.stderr)

    def test_file_with_empty_line_or_invalid_url_fails_atomically(self):
        for payload in (
            b"https://example.com/?a=1\n\nhttps://example.com/?b=2\n",
            b"https://example.com/?a=1\nnot a url\nhttps://example.com/?b=2\n",
            b"   \n",
        ):
            with tempfile.TemporaryDirectory() as temp_dir:
                path = Path(temp_dir) / "urls.txt"
                path.write_bytes(payload)
                proc = run_cli(["--file", str(path), "--keep-userinfo"])
                self.assertEqual(proc.returncode, 2, payload)
                self.assertEqual(proc.stdout, b"")
                self.assertTrue(proc.stderr.startswith(b"urlcanon: error:"), proc.stderr)
                self.assertEqual(path.read_bytes(), payload)

    def test_plain_stdin_invalid_last_line_is_atomic(self):
        payload = b"https://example.com/?utm_source=x\nhttps://example.com/ok\nbad\n"
        proc = run_cli(["-", "--keep-userinfo"], stdin=payload)
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(proc.stdout, b"")
        self.assertTrue(proc.stderr.startswith(b"urlcanon: error:"), proc.stderr)

    def test_file_is_not_rewritten_even_when_invalid(self):
        original = b"\xff\xfe not utf-8\n"
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "bad.txt"
            path.write_bytes(original)
            proc = run_cli(["--file", str(path)])
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(proc.stdout, b"")
            self.assertIn(b"UTF-8", proc.stderr)
            self.assertEqual(path.read_bytes(), original)

    def test_missing_file_is_an_io_error_and_writes_no_stdout(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "does-not-exist.txt"
            proc = run_cli(["--file", str(path)])
            self.assertEqual(proc.returncode, 1)
            self.assertEqual(proc.stdout, b"")
            self.assertTrue(proc.stderr.startswith(b"urlcanon: error:"), proc.stderr)
            self.assertEqual(list(Path(temp_dir).iterdir()), [])

    def test_multiple_or_missing_input_modes_exit_2(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "urls.txt"
            path.write_text("https://example.com/\n", encoding="utf-8")
            for args in (
                [],
                ["--file", str(path), "https://example.com/"],
                ["--file", str(path), "--file", str(path)],
                ["-", "https://example.com/"],
                ["https://example.com/", "-"],
                ["-", "-"],
                ["--strip", "session"],
            ):
                with self.subTest(args=args):
                    proc = run_cli(args, stdin=b"")
                    self.assertEqual(proc.returncode, 2)
                    self.assertEqual(proc.stdout, b"")
                    self.assertTrue(proc.stderr)

    def test_invalid_option_usage_exits_2_with_empty_stdout(self):
        for args in (
            ["--no-such-flag", "https://example.com/"],
            ["--strip"],
            ["--keep"],
            ["--file"],
            ["--strip", "", "https://example.com/"],
            ["--keep", "", "https://example.com/"],
        ):
            with self.subTest(args=args):
                proc = run_cli(args)
                self.assertEqual(proc.returncode, 2)
                self.assertEqual(proc.stdout, b"")
                self.assertTrue(proc.stderr)

    def test_help_and_version_exit_0(self):
        for flag in ("--help", "-h"):
            proc = run_cli([flag])
            self.assertEqual(proc.returncode, 0)
            help_text = proc.stdout.decode("utf-8")
            for option in ("--file", "--batch", "--keep-userinfo", "--keep-tracking", "--strip", "--keep"):
                self.assertIn(option, help_text)
            self.assertEqual(proc.stderr, b"")
        version = run_cli(["--version"])
        self.assertEqual(version.returncode, 0)
        self.assertEqual(version.stdout.decode("ascii").strip(), "urlcanon 1.0.0")
        self.assertEqual(version.stderr, b"")

    def test_unicode_output_is_ascii_escaped_and_parses(self):
        proc = run_cli(["--", "https://example.com/café?q=猫&a=1#f"])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertTrue(proc.stdout.startswith(b"["))
        self.assertTrue(all(byte < 128 for byte in proc.stdout))
        result = json.loads(proc.stdout.decode("ascii"))[0]
        self.assertEqual(result["normalized_url"], "https://example.com/café?a=1&q=猫")
        self.assertEqual(result["query_count"], 2)
        self.assertTrue(result["had_fragment"])
        batch = run_cli(["--batch", "-"], stdin=(json.dumps({"url": "https://example.com/café?q=猫"}) + "\n").encode("utf-8"))
        self.assertEqual(batch.returncode, 0, batch.stderr)
        self.assertTrue(all(byte < 128 for byte in batch.stdout))
        self.assertEqual(json.loads(batch.stdout.decode("ascii"))["normalized_url"], "https://example.com/café?q=猫")


if __name__ == "__main__":
    unittest.main()
