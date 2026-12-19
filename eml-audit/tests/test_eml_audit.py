"""Unit and CLI tests for eml-audit."""
from __future__ import annotations

import base64
import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from email.message import EmailMessage
from pathlib import Path

from eml_audit import EmailAuditError, audit_bytes, render_report
from eml_audit.__main__ import main

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def text_message() -> EmailMessage:
    msg = EmailMessage()
    msg["From"] = "Alice <alice@example.com>"
    msg["To"] = "Bob <bob@example.com>"
    msg["Subject"] = "Hello"
    msg["Date"] = "Fri, 19 Dec 2026 09:00:00 +0800"
    msg["Message-ID"] = "<demo@example.com>"
    msg.set_content("Secret body text")
    return msg


def raw_message(body: bytes = b"body", *, to: str = "bob@example.com", sender: str = "alice@example.com") -> bytes:
    return (
        f"From: {sender}\r\nTo: {to}\r\nSubject: Test\r\nDate: Fri, 19 Dec 2026 09:00:00 +0800\r\nMessage-ID: <id@example.com>\r\nMIME-Version: 1.0\r\n".encode("ascii") + body
    )


class HeaderAuditTests(unittest.TestCase):
    def test_clean_plain_message(self):
        report = audit_bytes(text_message().as_bytes())
        self.assertEqual(report["findings"], [])
        self.assertEqual(report["summary"], {"findings": 0, "warnings": 0, "errors": 0, "attachments": 0, "oversized_attachments": 0})
        self.assertEqual(report["headers"]["subject"], "Hello")
        self.assertEqual(report["headers"]["message_id"], "<demo@example.com>")
        self.assertNotIn("Secret body text", render_report(report))

    def test_encoded_unicode_header_is_decoded_and_clipped(self):
        subject = "主题" * 150
        msg = text_message()
        msg.replace_header("Subject", subject)
        report = audit_bytes(msg.as_bytes())
        self.assertEqual(len(report["headers"]["subject"]), 200)
        self.assertTrue(report["headers"]["subject"].startswith("主题"))

    def test_missing_required_headers_warn_in_order(self):
        report = audit_bytes(b"X-Test: only\r\n\r\nbody\r\n")
        self.assertEqual([item["code"] for item in report["findings"]], ["missing_header"] * 4)
        self.assertEqual([item["field"] for item in report["findings"]], ["From", "To", "Subject", "Date"])
        self.assertIsNone(report["headers"]["from"])
        self.assertEqual(report["summary"]["warnings"], 4)

    def test_empty_folded_required_header_is_reported(self):
        msg = text_message()
        del msg["Subject"]
        raw = msg.as_bytes().replace(b"\r\n\r\n", b"\r\nSubject: \r\n\r\n", 1)
        report = audit_bytes(raw)
        self.assertIn({"code": "missing_header", "field": "Subject", "severity": "warning", "detail": "Required header 'Subject' is missing or empty."}, report["findings"])

    def test_multiple_from_addresses_are_reported_once(self):
        report = audit_bytes(raw_message(sender="Alice <alice@example.com>, Carol <carol@example.com>, alice@EXAMPLE.com"))
        multi = [item for item in report["findings"] if item["code"] == "multiple_from_addresses"]
        self.assertEqual(len(multi), 1)
        self.assertIn("2 distinct", multi[0]["detail"])

    def test_invalid_from_header_is_reported(self):
        report = audit_bytes(raw_message(sender="not an address"))
        codes = {item["code"] for item in report["findings"]}
        self.assertIn("invalid_from_header", codes)

    def test_reply_to_different_domain_warns(self):
        msg = text_message()
        msg["Reply-To"] = "Support <help@other.example>"
        report = audit_bytes(msg.as_bytes())
        mismatch = [item for item in report["findings"] if item["code"] == "domain_mismatch"]
        self.assertEqual(len(mismatch), 1)
        self.assertEqual(mismatch[0]["field"], "Reply-To")
        self.assertIn("other.example", mismatch[0]["detail"])

    def test_return_path_domain_is_compared_case_insensitively(self):
        msg = text_message()
        msg["Return-Path"] = "<bounce@EXAMPLE.COM>"
        report = audit_bytes(msg.as_bytes())
        self.assertFalse(any(item["code"] == "domain_mismatch" for item in report["findings"]))
        msg.replace_header("Return-Path", "<bounce@bounce.example>")
        report = audit_bytes(msg.as_bytes())
        mismatch = [item for item in report["findings"] if item["code"] == "domain_mismatch"]
        self.assertEqual([item["field"] for item in mismatch], ["Return-Path"])

    def test_authentication_results_are_summarized_not_live_verified(self):
        msg = text_message()
        msg["Authentication-Results"] = "mx.example.com; spf=pass smtp.mailfrom=example.com; dkim=pass header.d=example.com; dmarc=pass"
        report = audit_bytes(msg.as_bytes())
        self.assertEqual(report["authentication_results"], {"spf": "pass", "dkim": "pass", "dmarc": "pass"})
        clean = audit_bytes(text_message().as_bytes())
        self.assertEqual(clean["authentication_results"], {"spf": "unknown", "dkim": "unknown", "dmarc": "unknown"})

    def test_multiple_authentication_headers_use_latest_status(self):
        raw = raw_message() + b"Authentication-Results: first.example; spf=pass; dkim=pass; dmarc=pass\r\nAuthentication-Results: second.example; spf=fail; dkim=none; dmarc=fail\r\n"
        report = audit_bytes(raw)
        self.assertEqual(report["authentication_results"], {"spf": "fail", "dkim": "none", "dmarc": "fail"})
        raw2 = raw_message() + b"Authentication-Results: first; spf=fail; dkim=fail; dmarc=fail\r\nAuthentication-Results: second; spf=pass; dkim=pass; dmarc=pass\r\n"
        self.assertEqual(audit_bytes(raw2)["authentication_results"], {"spf": "pass", "dkim": "pass", "dmarc": "pass"})

class AttachmentTests(unittest.TestCase):
    def test_attachment_metadata_no_body_leak(self):
        msg = text_message()
        msg.add_attachment(b"attachment-secret-payload", maintype="application", subtype="octet-stream", filename="report.bin")
        report = audit_bytes(msg.as_bytes())
        self.assertEqual(len(report["attachments"]), 1)
        item = report["attachments"][0]
        self.assertEqual(item["filename"], "report.bin")
        self.assertEqual(item["content_type"], "application/octet-stream")
        self.assertEqual(item["bytes"], 25)
        self.assertFalse(item["oversized"])
        output = render_report(report)
        self.assertNotIn("attachment-secret-payload", output)
        self.assertNotIn("Secret body text", output)
        self.assertEqual(report["summary"]["attachments"], 1)

    def test_oversized_attachment_warns_and_is_not_decoded(self):
        msg = text_message()
        msg.add_attachment(b"x" * 100, maintype="application", subtype="octet-stream", filename="large.bin")
        report = audit_bytes(msg.as_bytes(), max_attachment_bytes=50)
        self.assertEqual(report["attachments"][0]["bytes"], 100)
        self.assertTrue(report["attachments"][0]["oversized"])
        finding = [item for item in report["findings"] if item["code"] == "attachment_too_large"]
        self.assertEqual(len(finding), 1)
        self.assertIn("not decoded", finding[0]["detail"])
        self.assertEqual(report["summary"]["oversized_attachments"], 1)

    def test_base64_size_is_computed_without_dumping_payload(self):
        raw = raw_message(b"MIME-Version: 1.0\r\nContent-Type: application/octet-stream\r\nContent-Disposition: attachment; filename=encoded.bin\r\nContent-Transfer-Encoding: base64\r\n\r\n" + base64.b64encode(b"A" * 1000) + b"\r\n")
        report = audit_bytes(raw)
        self.assertEqual(report["attachments"][0]["bytes"], 1000)
        self.assertEqual(report["attachments"][0]["filename"], "encoded.bin")

    def test_quoted_printable_size_is_computed_without_dumping_payload(self):
        raw = raw_message(b"MIME-Version: 1.0\r\nContent-Type: text/plain\r\nContent-Disposition: attachment; filename=q.txt\r\nContent-Transfer-Encoding: quoted-printable\r\n\r\nhello=20world=\r\nagain\r\n")
        report = audit_bytes(raw)
        self.assertEqual(report["attachments"][0]["bytes"], len(b"hello worldagain\r\n"))
        self.assertEqual(report["attachments"][0]["content_type"], "text/plain")

    def test_attachment_name_is_available_for_disposition_without_filename(self):
        raw = raw_message(b"MIME-Version: 1.0\r\nContent-Type: application/pdf; name=fallback.pdf\r\nContent-Disposition: attachment\r\nContent-Transfer-Encoding: base64\r\n\r\n" + base64.b64encode(b"pdf") + b"\r\n")
        report = audit_bytes(raw)
        self.assertEqual(report["attachments"][0]["filename"], "fallback.pdf")

    def test_embedded_rfc822_attachment_is_not_descended_into(self):
        inner = EmailMessage()
        inner["From"] = "inner@example.com"
        inner["To"] = "dest@example.com"
        inner["Subject"] = "Nested"
        inner.set_content("nested-secret")
        msg = text_message()
        msg.add_attachment(inner, filename="nested.eml")
        report = audit_bytes(msg.as_bytes())
        self.assertEqual(len(report["attachments"]), 1)
        self.assertIn(report["attachments"][0]["bytes"], (len(inner.as_bytes()), len(inner.as_string().encode("utf-8", "surrogateescape"))))
        self.assertNotIn("nested-secret", render_report(report))
        self.assertEqual(report["summary"]["attachments"], 1)

    def test_filename_is_decoded_from_encoded_word(self):
        raw = raw_message(b"MIME-Version: 1.0\r\nContent-Type: application/octet-stream\r\nContent-Disposition: attachment; filename*=utf-8''%E4%B8%AD%E6%96%87.txt\r\nContent-Transfer-Encoding: base64\r\n\r\n" + base64.b64encode(b"data") + b"\r\n")
        report = audit_bytes(raw)
        self.assertEqual(report["attachments"][0]["filename"], "中文.txt")

class ValidationAndSerializationTests(unittest.TestCase):
    def test_bom_is_accepted(self):
        report = audit_bytes(b"\xef\xbb\xbf" + text_message().as_bytes())
        self.assertEqual(report["findings"], [])

    def test_invalid_or_empty_input_raises_audit_error(self):
        for payload in (b"", b"  \r\n", b"\xff\xfe", b"\xd0\xbf\xd1\x80\xd0\xb8\xd0\xb2\xd0\xb5\xd1\x82"):
            with self.subTest(payload=payload), self.assertRaises(EmailAuditError):
                audit_bytes(payload)

    def test_invalid_options_are_rejected(self):
        with self.assertRaises(ValueError):
            audit_bytes(b"From: a@example.com\r\n\r\n", max_attachment_bytes=0)
        with self.assertRaises(ValueError):
            audit_bytes(b"From: a@example.com\r\n\r\n", max_attachment_bytes=True)
        with self.assertRaises(TypeError):
            audit_bytes("not bytes")  # type: ignore[arg-type]

    def test_report_json_is_stable_and_newline_terminated(self):
        report = audit_bytes(text_message().as_bytes())
        text = render_report(report)
        self.assertEqual(text, json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n")
        self.assertEqual(text, render_report(report))
        self.assertTrue(text.endswith("\n"))

    def test_single_line_collapse_for_headers(self):
        raw = b"From: Alice <alice@example.com>\r\nTo: bob@example.com\r\nSubject: line1\r\n line2\r\nDate: Fri, 19 Dec 2026 09:00:00 +0800\r\n\r\n"
        report = audit_bytes(raw)
        self.assertEqual(report["headers"]["subject"], "line1 line2")

class CliTests(unittest.TestCase):
    def run_in_process(self, argv, *, stdin_bytes=b""):
        out = io.StringIO()
        err = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(argv, stdin=io.BytesIO(stdin_bytes), stdout=out, stderr=err)
        return code, out.getvalue(), err.getvalue()

    def test_stdin_clean_input_exit_zero(self):
        code, out, err = self.run_in_process([], stdin_bytes=text_message().as_bytes())
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(json.loads(out)["findings"], [])

    def test_file_finding_is_exit_one_and_read_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "warn.eml"
            original = raw_message(sender="alice@example.com, other@example.com")
            path.write_bytes(original)
            code, out, err = self.run_in_process([str(path)])
            self.assertEqual((code, err), (1, ""))
            self.assertEqual(path.read_bytes(), original)
            self.assertIn("multiple_from_addresses", [f["code"] for f in json.loads(out)["findings"]])

    def test_submodule_runs_as_real_cli(self):
        import os
        env = os.environ.copy()
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        proc = subprocess.run([sys.executable, "-B", "-m", "eml_audit", "-"], cwd=PROJECT_ROOT, env=env, input=text_message().as_bytes(), capture_output=True, check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(json.loads(proc.stdout.decode("utf-8"))["findings"], [])
        self.assertEqual(proc.stderr, b"")

    def test_custom_attachment_limit_flag(self):
        msg = text_message()
        msg.add_attachment(b"1234567890", maintype="application", subtype="octet-stream", filename="tiny.bin")
        code, out, err = self.run_in_process(["--max-attachment-bytes", "5", "-"], stdin_bytes=msg.as_bytes())
        self.assertEqual((code, err), (1, ""))
        self.assertEqual(json.loads(out)["summary"]["oversized_attachments"], 1)

    def test_missing_or_invalid_input_exit_two_without_stdout(self):
        for payload in (b"", b"\xff", b"not a message"):
            with self.subTest(payload=payload):
                code, out, err = self.run_in_process(["-"], stdin_bytes=payload)
                self.assertEqual((code, out), (2, ""))
                self.assertTrue(err)
        with tempfile.TemporaryDirectory() as tmp:
            code, out, err = self.run_in_process([str(Path(tmp) / "absent.eml")])
            self.assertEqual((code, out), (2, ""))
            self.assertTrue(err)

    def test_invalid_attachment_limit_usage_error(self):
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as caught:
                main(["--max-attachment-bytes", "0", "-"], stdin=io.BytesIO(b""))
        self.assertEqual(caught.exception.code, 2)

    def test_cli_output_is_utf8_json(self):
        msg = text_message()
        msg.replace_header("Subject", "测试邮件")
        code, out, err = self.run_in_process(["-"], stdin_bytes=msg.as_bytes())
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["headers"]["subject"], "测试邮件")
        self.assertIn("测试邮件", out)


if __name__ == "__main__":
    unittest.main()
