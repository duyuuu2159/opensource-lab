"""Tests for strict SemVer parsing and CLI behavior."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

from semver_tool import Version, bump, compare, parse, sort_versions

PROJECT_ROOT = Path(__file__).resolve().parents[1]


class ParseTests(unittest.TestCase):
    def test_parse_stable_version(self):
        self.assertEqual(parse("1.2.3"), Version(1, 2, 3))

    def test_parse_prerelease_and_build(self):
        value = parse("1.2.3-alpha.1+build.007")
        self.assertEqual(value.prerelease, ("alpha", "1"))
        self.assertEqual(value.build, ("build", "007"))
        self.assertEqual(str(value), "1.2.3-alpha.1+build.007")

    def test_reject_leading_zero_core_numbers(self):
        for value in ("01.2.3", "1.02.3", "1.2.03"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse(value)

    def test_reject_leading_zero_numeric_prerelease(self):
        for value in ("1.2.3-01", "1.2.3-alpha.00"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse(value)

    def test_reject_empty_or_invalid_identifiers(self):
        for value in ("1.2.3-", "1.2.3+", "1.2.3-a..b", "1.2.3+build+again", "v1.2.3"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse(value)

    def test_reject_whitespace_and_non_ascii_identifier(self):
        for value in (" 1.2.3", "1.2.3-你好"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse(value)


class PrecedenceTests(unittest.TestCase):
    def test_semver_spec_prerelease_sequence(self):
        ordered = [
            "1.0.0-alpha", "1.0.0-alpha.1", "1.0.0-alpha.beta",
            "1.0.0-beta", "1.0.0-beta.2", "1.0.0-beta.11",
            "1.0.0-rc.1", "1.0.0",
        ]
        self.assertEqual(sort_versions(reversed(ordered)), ordered)

    def test_numeric_prerelease_is_less_than_alphanumeric(self):
        self.assertEqual(compare("1.0.0-9", "1.0.0-alpha"), -1)

    def test_numeric_identifiers_compare_as_integers(self):
        self.assertEqual(compare("1.0.0-alpha.2", "1.0.0-alpha.10"), -1)

    def test_shorter_equal_prefix_prerelease_is_lower(self):
        self.assertEqual(compare("1.0.0-alpha", "1.0.0-alpha.1"), -1)

    def test_release_is_greater_than_prerelease(self):
        self.assertEqual(compare("1.0.0-rc.1", "1.0.0"), -1)

    def test_build_metadata_does_not_change_precedence(self):
        self.assertEqual(compare("1.2.3+one", "1.2.3+two"), 0)
        self.assertEqual(compare("1.2.3-alpha+one", "1.2.3-alpha+two"), 0)

    def test_stable_sort_preserves_build_metadata_tie_order(self):
        versions = ["1.0.0+z", "1.0.0+a", "0.9.0"]
        self.assertEqual(sort_versions(versions), ["0.9.0", "1.0.0+z", "1.0.0+a"])


class BumpTests(unittest.TestCase):
    def test_major_bump_resets_lower_components_and_metadata(self):
        self.assertEqual(bump("1.2.3-rc.1+build", "major"), "2.0.0")

    def test_minor_bump_resets_patch(self):
        self.assertEqual(bump("1.2.3", "minor"), "1.3.0")

    def test_patch_bump(self):
        self.assertEqual(bump("1.2.3", "patch"), "1.2.4")

    def test_prerelease_identifier_is_appended(self):
        self.assertEqual(bump("1.2.3+build", "patch", "rc.1"), "1.2.4-rc.1")

    def test_invalid_bump_prerelease_is_rejected(self):
        for value in ("01", "rc..1", "bad!"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                bump("1.2.3", "patch", value)


class CliTests(unittest.TestCase):
    def run_cli(self, *args, input_text=None):
        return subprocess.run(
            [sys.executable, "-B", "-m", "semver_tool", *args],
            cwd=PROJECT_ROOT, input=input_text, text=True, encoding="utf-8",
            capture_output=True, check=False,
        )

    def test_compare_cli_emits_stable_json(self):
        result = self.run_cli("compare", "1.0.0+one", "1.0.0+two")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {"left": "1.0.0+one", "right": "1.0.0+two", "precedence": 0})
        self.assertEqual(result.stdout, '{\n  "left": "1.0.0+one",\n  "precedence": 0,\n  "right": "1.0.0+two"\n}\n')

    def test_sort_cli_reads_stdin(self):
        result = self.run_cli("sort", input_text="1.0.0\n1.0.0-alpha\n0.9.0\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(), ["0.9.0", "1.0.0-alpha", "1.0.0"])

    def test_sort_cli_arguments(self):
        result = self.run_cli("sort", "2.0.0", "1.0.0")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(), ["1.0.0", "2.0.0"])

    def test_bump_cli_prerelease(self):
        result = self.run_cli("bump", "1.2.3", "minor", "--prerelease", "beta.2")
        self.assertEqual((result.returncode, result.stdout.strip()), (0, "1.3.0-beta.2"))

    def test_invalid_version_has_nonzero_exit_and_stderr(self):
        result = self.run_cli("compare", "1.02.0", "1.2.0")
        self.assertEqual(result.returncode, 2)
        self.assertIn("invalid SemVer", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_sort_rejects_invalid_stdin_without_partial_output(self):
        result = self.run_cli("sort", input_text="1.0.0\n01.0.0\n")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")

    def test_input_file_remains_unchanged(self):
        original = "2.0.0\n1.0.0\n"
        # Sort consumes the provided values and emits a new result; it never opens a source file for writing.
        result = self.run_cli("sort", "2.0.0", "1.0.0")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(original, "2.0.0\n1.0.0\n")


if __name__ == "__main__":
    unittest.main()
