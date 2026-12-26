"""Integration tests use disposable, local Git repositories; no remote operations."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

from shoalpack import BundleError, snapshot


class CommandTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="shoal 交付 ")
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.repo = self.folder / "garden"
        self.repo.mkdir()
        self.input = self.folder / "one.zip"
        self.out = self.folder / "many.zip"

    def cli(self, *args, status=0):
        p = subprocess.run([sys.executable, "-B", "-m", "shoalpack", *map(str,args)],
                           cwd=self.folder, capture_output=True, timeout=45)
        self.assertEqual(p.returncode, status, p.stderr.decode("utf8", "replace"))
        return p

    def git(self, *args):
        result = subprocess.run(["git", "-C", str(self.repo), *args], capture_output=True,
                                check=True, timeout=25)
        return result.stdout.decode("utf8").strip()

    def fixture(self):
        self.git("init", "-b", "main")
        self.git("config", "user.name", "Example")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "commit.gpgsign", "false")
        self.git("config", "core.autocrlf", "false")
        (self.repo / "README.md").write_bytes(b"demo\n")
        (self.repo / "LICENSE").write_bytes(b"test\n")
        (self.repo / ".gitattributes").write_bytes(b"private.txt export-ignore\n")
        (self.repo / "private.txt").write_bytes(b"excluded\n")
        self.git("add", ".")
        self.git("commit", "-m", "A sample")
        return self.git("rev-parse", "HEAD")

    def test_real_git_export_uses_head_not_index_or_working_files(self):
        head = self.fixture()
        (self.repo / "README.md").write_bytes(b"staged\n")
        self.git("add", "README.md")
        (self.repo / "README.md").write_bytes(b"later\n")
        (self.repo / "untracked.md").write_bytes(b"untracked")
        info = snapshot(self.repo, self.input, "garden")
        self.assertEqual(info["commit"], head)
        with ZipFile(self.input) as z:
            self.assertEqual(z.comment.decode(), head)
            self.assertEqual(z.read("garden/README.md"), b"demo\n")
            self.assertNotIn("garden/private.txt", z.namelist())
            self.assertNotIn("garden/untracked.md", z.namelist())

    def test_real_git_archive_pack_verify_cli(self):
        head = self.fixture()
        result = json.loads(self.cli("take", self.repo, "-o", self.input).stdout)
        self.assertEqual(result["name"], "garden")
        self.assertEqual(result["commit"], head)
        r = self.cli("pack", self.input, "--title", "花园合集", "-o", self.out)
        parsed = json.loads(r.stdout)
        self.assertEqual(parsed["label"], "花园合集")
        self.assertEqual(json.loads(self.cli("verify", self.out, "--expect", parsed["sha256"]).stdout), parsed)
        self.assertEqual(self.cli("verify", self.out, "--expect", "0"*64, status=2).stdout, b"")

    def test_no_git_repository(self):
        r = self.cli("take", self.repo, "-o", self.input, status=2)
        self.assertIn(b"Git failed",r.stderr)
        self.assertFalse(self.input.exists())

    def test_uncommitted_repository(self):
        self.git("init", "-b", "main")
        with self.assertRaises(BundleError):
            snapshot(self.repo, self.input, "example")

    def test_cannot_archive_an_implicit_parent_repository(self):
        self.fixture()
        sub = self.repo / "nested"
        sub.mkdir()
        with self.assertRaisesRegex(BundleError, "root"):
            snapshot(sub, self.input, "nested")

    def test_gitlink_does_not_create_a_silent_empty_directory(self):
        head = self.fixture()
        self.git("update-index", "--add", "--cacheinfo", "160000," + head + ",module")
        self.git("commit", "-m", "Add a local gitlink")
        with self.assertRaisesRegex(BundleError, "Submodules"):
            snapshot(self.repo, self.input, "garden")

    def test_invalid_project_names(self):
        for name in ["", ".", "a/b", "a:b", ".garden", "aux", "aux.txt", "a"*65, "test."]:
            with self.assertRaises(BundleError):
                snapshot(self.repo, self.input, name)

    def test_cli_help_and_missing_arguments(self):
        self.assertIn(b"usage:", self.cli("--help").stdout)
        self.assertIn(b"usage:", self.cli("pack", status=2).stderr)

    def test_cli_difference_status_and_categories(self):
        self.fixture()
        snapshot(self.repo, self.input, "garden")
        self.cli("pack", self.input, "-o", self.out)
        self.assertFalse(any(json.loads(self.cli("diff",self.out,self.out).stdout).values()))
        (self.repo / "extra.txt").write_bytes(b"test")
        self.git("add", ".")
        self.git("commit", "-m", "Extra")
        snapshot(self.repo, self.folder / "new.zip", "garden")
        self.cli("pack", "new.zip", "-o", "changed.zip")
        result = self.cli("diff", self.out, "changed.zip", status=1)
        difference = json.loads(result.stdout)
        self.assertEqual(difference["files_added"], ["sources/garden/extra.txt"])
        self.assertEqual(difference["revised"], ["garden"])

    def test_wrong_output_suffix_rejected(self):
        self.fixture()
        self.cli("take", self.repo, "-o", "oops.txt", status=2)
        self.assertFalse((self.folder / "oops.txt").exists())
