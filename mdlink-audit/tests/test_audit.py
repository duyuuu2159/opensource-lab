from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from mdlink_audit import audit_path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class AuditPathTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(dir=PROJECT_ROOT)
        self.root = Path(self.temp.name)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_existing_and_missing_targets_include_source_line_and_paths(self) -> None:
        (self.root / "present.txt").write_text("ok", encoding="utf-8")
        markdown = self.root / "guide.md"
        markdown.write_text("[present](present.txt)\n![missing](missing.png)\n", encoding="utf-8")

        findings = audit_path(markdown)

        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].as_dict(), {
            "source": "guide.md",
            "line": 2,
            "target": "missing.png",
            "missing_target": "missing.png",
        })

    def test_ignores_web_mail_phone_protocol_relative_and_anchor_targets(self) -> None:
        markdown = self.root / "links.md"
        markdown.write_text(
            "[http](http://example.test/a) [https](https://example.test) "
            "[mail](mailto:hello@example.test) [phone](tel:+15551234567) "
            "[cdn](//cdn.example.test/a) [anchor](#section)\n"
            "`[code](not-a-file.md)`\n"
            "```md\n[code block](also-not-a-file.md)\n```\n",
            encoding="utf-8",
        )

        self.assertEqual(audit_path(markdown), [])

    def test_decodes_percent_encoded_spaces(self) -> None:
        (self.root / "notes for review.txt").write_text("ok", encoding="utf-8")
        markdown = self.root / "encoded.md"
        markdown.write_text("[notes](notes%20for%20review.txt)\n", encoding="utf-8")

        self.assertEqual(audit_path(markdown), [])

    def test_directory_scan_recurses_and_sorts_findings(self) -> None:
        nested = self.root / "nested"
        nested.mkdir()
        (self.root / "z.md").write_text("[missing](z-missing.md)\n", encoding="utf-8")
        (nested / "a.md").write_text("[missing](a-missing.md)\n", encoding="utf-8")
        (nested / "ok.md").write_text("[anchor](#part)\n", encoding="utf-8")

        findings = audit_path(self.root)

        self.assertEqual([finding.source for finding in findings], ["nested/a.md", "z.md"])
        self.assertEqual([finding.target for finding in findings], ["a-missing.md", "z-missing.md"])

    def test_cli_exit_status_and_json_output(self) -> None:
        markdown = self.root / "cli.md"
        markdown.write_text("[lost](lost.txt)\n", encoding="utf-8")
        env = os.environ.copy()
        env["PYTHONDONTWRITEBYTECODE"] = "1"

        broken = subprocess.run(
            [sys.executable, "-B", "-m", "mdlink_audit", str(markdown)],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )
        self.assertEqual(broken.returncode, 1, broken.stderr)
        payload = json.loads(broken.stdout)
        self.assertEqual(payload[0]["source"], "cli.md")
        self.assertEqual(payload[0]["target"], "lost.txt")

        markdown.write_text("[anchor](#part)\n", encoding="utf-8")
        clean = subprocess.run(
            [sys.executable, "-B", "-m", "mdlink_audit", str(markdown)],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )
        self.assertEqual(clean.returncode, 0, clean.stderr)
        self.assertEqual(json.loads(clean.stdout), [])

    def test_bad_argument_uses_argparse_exit_code(self) -> None:
        missing = self.root / "absent.md"
        result = subprocess.run(
            [sys.executable, "-B", "-m", "mdlink_audit", str(missing)],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("usage: mdlink-audit", result.stderr)


if __name__ == "__main__":
    unittest.main()
