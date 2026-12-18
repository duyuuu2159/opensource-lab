import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]

class EnvAuditTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.example = self.base / ".env.example"
        self.actual = self.base / ".env"

    def write(self, path, text):
        path.write_text(text, encoding="utf-8")

    def run_cli(self, *args):
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        return subprocess.run([sys.executable, "-B", "-m", "env_audit", *map(str, args)], cwd=ROOT, env=env, text=True, capture_output=True)

    def audit(self):
        from env_audit.core import audit
        return audit(self.example, self.actual)

    def test_matching_keys(self):
        self.write(self.example, "A=one\nB=two\n"); self.write(self.actual, "A=x\nB=y\n")
        r = self.audit()
        self.assertEqual((r["missing"], r["extra"], r["duplicates"], r["errors"]), ([], [], [], []))

    def test_missing_key(self):
        self.write(self.example, "A=1\nB=2\n"); self.write(self.actual, "A=x\n")
        self.assertEqual(self.audit()["missing"], ["B"])

    def test_extra_key(self):
        self.write(self.example, "A=1\n"); self.write(self.actual, "A=x\nC=y\n")
        self.assertEqual(self.audit()["extra"], ["C"])

    def test_duplicate_keys_track_lines(self):
        self.write(self.example, "A=1\n"); self.write(self.actual, "A=x\nA=y\n")
        self.assertEqual(self.audit()["duplicates"], [{"key": "A", "lines": [1, 2]}])

    def test_export_blank_and_comments(self):
        self.write(self.example, "# hi\n\nA=1\nB=2\n"); self.write(self.actual, " # comment\nexport A=x\nexport   B=y\n")
        self.assertEqual(self.audit()["errors"], [])
        self.assertEqual(self.audit()["missing"], [])

    def test_export_without_space_is_not_prefix(self):
        self.write(self.example, "A=1\n"); self.write(self.actual, "exportA=x\n")
        self.assertEqual(self.audit()["extra"], ["exportA"])

    def test_line_without_equals(self):
        self.write(self.example, "A=1\n"); self.write(self.actual, "A=x\nBADLINE\n")
        self.assertEqual(self.audit()["errors"], [{"file": "env", "line": 2, "kind": "missing_equals"}])

    def test_invalid_key_and_value_never_returned(self):
        self.write(self.example, "A=1\n"); self.write(self.actual, "BAD-KEY=TOP_SECRET_VALUE\n")
        result = json.dumps(self.audit())
        self.assertIn("invalid_key", result)
        self.assertNotIn("TOP_SECRET_VALUE", result)

    def test_utf8_bom(self):
        self.example.write_bytes(b"\xef\xbb\xbfA=one\n"); self.actual.write_bytes(b"\xef\xbb\xbfA=two\n")
        self.assertEqual(self.audit()["missing"], [])

    def test_cli_success_and_json_redacts_values(self):
        self.write(self.example, "TOKEN=expected-secret\n"); self.write(self.actual, "TOKEN=actual-secret\n")
        p = self.run_cli("--example", self.example, "--env", self.actual, "--json")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertNotIn("actual-secret", p.stdout)
        self.assertEqual(json.loads(p.stdout)["missing"], [])

    def test_cli_findings_exit_one(self):
        self.write(self.example, "NEEDED=x\n"); self.write(self.actual, "EXTRA=secret\n")
        p = self.run_cli("--example", self.example, "--env", self.actual, "--json")
        self.assertEqual(p.returncode, 1)
        self.assertNotIn("secret", p.stdout)

    def test_cli_read_error_exit_two(self):
        self.write(self.example, "A=x\n")
        p = self.run_cli("--example", self.example, "--env", self.base / "absent.env")
        self.assertEqual(p.returncode, 2)
        self.assertNotIn("A=x", p.stderr)

    def test_cli_help(self):
        p = self.run_cli("--help")
        self.assertEqual(p.returncode, 0)
        self.assertIn("--json", p.stdout)

if __name__ == "__main__":
    unittest.main()
