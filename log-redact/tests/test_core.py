import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from log_redact import compile_custom_patterns, redact_json, redact_text
from log_redact.cli import main

PROJECT_ROOT = Path(__file__).resolve().parents[1]


class RedactTextTests(unittest.TestCase):
    def test_github_aws_slack_and_jwt_tokens_are_masked(self):
        text = (
            "ghp_abcdefghijklmnopqrstuvwxyz123456"
            " AKIAABCDEFGHIJKLMNOP"
            " xoxb-1234567890-abcdef"
            " eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.signaturevalue"
        )
        masked = redact_text(text)
        self.assertNotIn("ghp_abcdefghijklmnopqrstuvwxyz123456", masked)
        self.assertNotIn("AKIAABCDEFGHIJKLMNOP", masked)
        self.assertNotIn("xoxb-1234567890-abcdef", masked)
        self.assertNotIn("eyJhbGciOiJIUzI1NiJ9", masked)
        self.assertGreaterEqual(masked.count("[REDACTED]"), 4)

    def test_pem_private_key_block_is_replaced(self):
        text = "before\n-----BEGIN PRIVATE KEY-----\nTOPSECRET\n-----END PRIVATE KEY-----\nafter"
        masked = redact_text(text)
        self.assertEqual(masked, "before\n[REDACTED]\nafter")
        self.assertNotIn("TOPSECRET", masked)

    def test_sensitive_key_value_preserves_quotes(self):
        text = "password=secret password\napi-key: \"abc\"\nnormal=value"
        masked = redact_text(text)
        self.assertIn("password=[REDACTED]", masked)
        self.assertIn("api-key: \"[REDACTED]\"", masked)
        self.assertIn("normal=value", masked)
        self.assertNotIn("secret password", masked)
        self.assertNotIn("abc", masked)

    def test_disabled_rule_leaves_matching_token(self):
        token = "ghp_abcdefghijklmnopqrstuvwxyz123456"
        self.assertIn(token, redact_text(token, disabled_rules=["github"]))

    def test_custom_pattern_is_replaced(self):
        patterns = compile_custom_patterns(["ticket=BUG-[0-9]+"])
        self.assertEqual(redact_text("ticket BUG-42", custom_patterns=patterns), "ticket [REDACTED]")

    def test_custom_empty_match_is_rejected(self):
        with self.assertRaises(ValueError):
            compile_custom_patterns(["empty=.*"])

    def test_custom_duplicate_names_are_rejected(self):
        with self.assertRaises(ValueError):
            compile_custom_patterns(["x=foo", "X=bar"])

    def test_replacement_must_not_be_empty(self):
        with self.assertRaises(ValueError):
            redact_text("secret=x", replacement="")

    def test_unknown_disabled_rule_is_rejected(self):
        with self.assertRaises(ValueError):
            redact_text("text", disabled_rules=["missing"])

class RedactJsonTests(unittest.TestCase):
    def test_json_sensitive_keys_and_nested_strings_are_masked(self):
        value = {"password": "secret", "nested": ["ghp_abcdefghijklmnopqrstuvwxyz123456", 3]}
        masked = redact_json(value)
        self.assertEqual(masked["password"], "[REDACTED]")
        self.assertNotIn("ghp_abcdefghijklmnopqrstuvwxyz123456", json.dumps(masked))
        self.assertEqual(masked["nested"][1], 3)
        self.assertEqual(value["password"], "secret")

    def test_json_non_sensitive_structure_is_preserved(self):
        value = {"ok": [1, True, None, {"name": "alice"}]}
        self.assertEqual(redact_json(value), value)

class CliTests(unittest.TestCase):
    def run_cli(self, *args, input_text=None):
        return subprocess.run([sys.executable, "-B", "-m", "log_redact", *args], cwd=PROJECT_ROOT, input=input_text, text=True, encoding="utf-8", capture_output=True)

    def test_cli_stdin_text(self):
        secret = "password=do-not-print"
        result = self.run_cli("-", input_text=secret)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("do-not-print", result.stdout)
        self.assertEqual(result.stdout, "password=[REDACTED]")

    def test_cli_json_mode_outputs_valid_json(self):
        secret = "actual-secret"
        result = self.run_cli("-", "--json", input_text=json.dumps({"token": secret, "count": 2}))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(secret, result.stdout)
        self.assertEqual(json.loads(result.stdout)["token"], "[REDACTED]")

    def test_cli_output_does_not_modify_source(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "input.log"
            target = Path(temp) / "output.log"
            source.write_text("secret=keep-out", encoding="utf-8")
            before = source.read_bytes()
            result = self.run_cli(str(source), "--output", str(target))
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(source.read_bytes(), before)
            self.assertNotIn("keep-out", target.read_text(encoding="utf-8"))

    def test_cli_same_output_path_is_rejected_without_change(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "input.log"
            source.write_text("secret=keep-out", encoding="utf-8")
            before = source.read_bytes()
            result = self.run_cli(str(source), "--output", str(source))
            self.assertEqual(result.returncode, 2)
            self.assertEqual(source.read_bytes(), before)

    def test_cli_invalid_json_has_no_partial_output(self):
        result = self.run_cli("-", "--json", input_text="{bad")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")

    def test_cli_custom_rule_and_disabled_rule(self):
        result = self.run_cli("-", "--custom", "ticket=BUG-[0-9]+", "--disable", "key-value", input_text="ticket BUG-7\npassword=visible")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("ticket [REDACTED]", result.stdout)
        self.assertIn("password=visible", result.stdout)

if __name__ == "__main__":
    unittest.main()
