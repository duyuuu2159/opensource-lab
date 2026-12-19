from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from pathlint.__main__ import build_parser, main
from pathlint.core import CODE_ORDER
from tests.support import make_risky_file

PROJECT_ROOT = Path(__file__).resolve().parents[1]


class CliInProcessTests(unittest.TestCase):
    def setUp(self) -> None:
        self._temporary = tempfile.TemporaryDirectory(prefix="pathlint-cli-")
        self.addCleanup(self._temporary.cleanup)
        self.base = Path(self._temporary.name)
        self.root = self.base / "root"
        self.root.mkdir()

    def _run(self, argv: list[str]) -> tuple[int, str, str]:
        stdout = io.StringIO()
        stderr = io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = main(argv)
        return code, stdout.getvalue(), stderr.getvalue()

    def test_clean_directory_outputs_json_and_exits_zero(self) -> None:
        (self.root / "notes.txt").write_text("hello", encoding="utf-8")
        (self.root / "nested").mkdir()
        (self.root / "nested" / "module.py").write_text("pass", encoding="utf-8")
        code, stdout, stderr = self._run([str(self.root)])
        self.assertEqual(code, 0)
        self.assertEqual(stderr, "")
        self.assertTrue(stdout.endswith("\n"))
        payload = json.loads(stdout)
        self.assertEqual(list(payload), ["scanned_dirs", "scanned_entries", "findings", "summary"])
        self.assertEqual(payload["scanned_dirs"], 2)
        self.assertEqual(payload["scanned_entries"], 3)
        self.assertEqual(payload["findings"], [])
        self.assertEqual(payload["summary"], {"total": 0, "by_code": {code: 0 for code in CODE_ORDER}})

    def test_findings_output_and_exit_one(self) -> None:
        nested = self.root / "nested"
        nested.mkdir()
        risky_name, risky_code = make_risky_file(nested)
        code, stdout, stderr = self._run([str(self.root)])
        self.assertEqual(code, 1)
        self.assertEqual(stderr, "")
        payload = json.loads(stdout)
        self.assertEqual(payload["scanned_dirs"], 2)
        self.assertEqual(payload["scanned_entries"], 2)
        self.assertEqual(len(payload["findings"]), 1)
        self.assertEqual(payload["findings"][0]["code"], risky_code)
        self.assertEqual(payload["findings"][0]["path"], f"nested/{risky_name}")
        self.assertEqual(payload["findings"][0]["component"], risky_name)
        self.assertTrue(all(isinstance(item["detail"], str) and item["detail"] for item in payload["findings"]))
        self.assertEqual(payload["summary"]["total"], 1)
        self.assertEqual(payload["summary"]["by_code"][risky_code], 1)
        self.assertEqual(sum(payload["summary"]["by_code"].values()), 1)
        self.assertEqual(self._run([str(self.root)])[1], stdout)

    def test_max_depth_option_is_forwarded(self) -> None:
        (self.root / "a" / "b").mkdir(parents=True)
        (self.root / "a" / "b" / "aux.log").write_text("x", encoding="utf-8")
        self.assertEqual(self._run([str(self.root)])[0], 1)
        for shallow in (["--max-depth", "2"], ["--max-depth=2"]):
            with self.subTest(argv=shallow):
                code, stdout, stderr = self._run([str(self.root), *shallow])
                self.assertEqual(code, 0)
                self.assertEqual(stderr, "")
                payload = json.loads(stdout)
                self.assertEqual(payload["findings"], [])
                self.assertEqual(payload["scanned_dirs"], 2)
                self.assertEqual(payload["scanned_entries"], 2)
        code, stdout, stderr = self._run(["--max-depth", "4", str(self.root)])
        self.assertEqual(code, 1)
        payload = json.loads(stdout)
        self.assertEqual(payload["findings"][0]["path"], "a/b/aux.log")
        self.assertEqual((payload["scanned_dirs"], payload["scanned_entries"]), (3, 3))
        code, stdout, stderr = self._run([str(self.root), "--max-depth", "0"])
        self.assertEqual(code, 0)
        payload = json.loads(stdout)
        self.assertEqual((payload["scanned_dirs"], payload["scanned_entries"]), (0, 0))

    def test_default_directory_is_current_working_directory(self) -> None:
        original = os.getcwd()
        self.addCleanup(os.chdir, original)
        os.chdir(self.root)
        risky_name, risky_code = make_risky_file(self.root)
        code, stdout, stderr = self._run([])
        self.assertEqual(code, 1)
        self.assertEqual(stderr, "")
        payload = json.loads(stdout)
        self.assertEqual([finding["path"] for finding in payload["findings"]], [risky_name])
        self.assertEqual([finding["code"] for finding in payload["findings"]], [risky_code])

    def test_missing_and_non_directory_roots_exit_two(self) -> None:
        absent = self.base / "absent"
        code, stdout, stderr = self._run([str(absent)])
        self.assertEqual(code, 2)
        self.assertEqual(stdout, "")
        self.assertIn("pathlint: error:", stderr)
        regular = self.root / "regular.txt"
        regular.write_text("not a directory", encoding="utf-8")
        code, stdout, stderr = self._run([str(regular)])
        self.assertEqual(code, 2)
        self.assertEqual(stdout, "")
        self.assertIn("not a directory", stderr)

    def test_bad_depth_arguments_are_usage_errors(self) -> None:
        for bad in ["-1", "-2", "abc", "1.5", "", "1x", "٢"]:
            with self.subTest(max_depth=bad):
                stderr = io.StringIO()
                with contextlib.redirect_stderr(stderr), self.assertRaises(SystemExit) as caught:
                    main([str(self.root), f"--max-depth={bad}"])
                self.assertEqual(caught.exception.code, 2)
                self.assertIn("invalid depth", stderr.getvalue())
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as caught:
            main(["--max-depth"])
        self.assertEqual(caught.exception.code, 2)
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as caught:
            main(["--unknown-option"])
        self.assertEqual(caught.exception.code, 2)
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as caught:
            main(["--help"])
        self.assertEqual(caught.exception.code, 0)

    def test_parser_accepts_zero_and_large_depths(self) -> None:
        parser = build_parser()
        self.assertEqual(parser.parse_args(["--max-depth", "0"]).max_depth, 0)
        self.assertEqual(parser.parse_args(["somewhere", "--max-depth", "999999999999"]).max_depth, 999999999999)
        defaults = parser.parse_args([])
        self.assertEqual(defaults.directory, ".")
        self.assertIsNone(defaults.max_depth)


class CliSubprocessTests(unittest.TestCase):
    def setUp(self) -> None:
        self._temporary = tempfile.TemporaryDirectory(prefix="pathlint-process-")
        self.addCleanup(self._temporary.cleanup)
        self.root = Path(self._temporary.name) / "root"
        self.root.mkdir()

    def _invoke(self, *arguments: str) -> subprocess.CompletedProcess[str]:
        environment = os.environ.copy()
        existing = environment.get("PYTHONPATH")
        environment["PYTHONPATH"] = str(PROJECT_ROOT) + (os.pathsep + existing if existing else "")
        environment["PYTHONDONTWRITEBYTECODE"] = "1"
        return subprocess.run(
            [sys.executable, "-B", "-m", "pathlint", *arguments],
            cwd=self.root,
            env=environment,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=30,
            check=False,
        )

    def test_module_invocation_clean_and_finding_exit_codes(self) -> None:
        (self.root / "fine.txt").write_text("ok", encoding="utf-8")
        clean = self._invoke()
        self.assertEqual(clean.returncode, 0, clean.stderr)
        self.assertEqual(clean.stderr, "")
        payload = json.loads(clean.stdout)
        self.assertEqual(payload["summary"]["total"], 0)
        self.assertEqual(payload["scanned_entries"], 1)
        (self.root / "LPT1.log").write_text("x", encoding="utf-8")
        dirty = self._invoke(str(self.root))
        self.assertEqual(dirty.returncode, 1, dirty.stderr)
        self.assertEqual(dirty.stderr, "")
        payload = json.loads(dirty.stdout)
        self.assertEqual(payload["findings"][0]["code"], "reserved_device_name")
        self.assertEqual(payload["findings"][0]["path"], "LPT1.log")
        self.assertEqual(payload["summary"]["total"], 1)

    def test_module_invocation_errors_exit_two(self) -> None:
        missing = self._invoke(str(self.root / "no-such-root"))
        self.assertEqual(missing.returncode, 2)
        self.assertEqual(missing.stdout, "")
        self.assertTrue(missing.stderr.startswith("pathlint: error:"))
        bad_depth = self._invoke(str(self.root), "--max-depth", "nope")
        self.assertEqual(bad_depth.returncode, 2)
        self.assertEqual(bad_depth.stdout, "")
        self.assertIn("usage: pathlint", bad_depth.stderr)

    def test_module_invocation_preserves_non_ascii_names_as_json(self) -> None:
        nested = self.root / "报告"
        nested.mkdir()
        (nested / "con.txt").write_text("x", encoding="utf-8")
        result = self._invoke(str(self.root))
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertTrue(result.stdout.isascii())
        payload = json.loads(result.stdout)
        self.assertEqual(payload["findings"][0]["path"], "报告/con.txt")
        self.assertEqual(payload["findings"][0]["component"], "con.txt")

    def test_module_invocation_relative_root_argument(self) -> None:
        (self.root / "sub").mkdir()
        risky_name, risky_code = make_risky_file(self.root / "sub")
        result = self._invoke("sub", "--max-depth", "1")
        self.assertEqual(result.returncode, 1, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["findings"][0]["path"], risky_name)
        self.assertEqual(payload["findings"][0]["code"], risky_code)
        self.assertEqual((payload["scanned_dirs"], payload["scanned_entries"]), (1, 1))


if __name__ == "__main__":
    unittest.main()
