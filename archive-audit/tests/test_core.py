import contextlib
import io
import json
import stat
import subprocess
import sys
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path

from archive_audit.core import ArchiveAuditError, audit_archive, report_json

PROJECT_ROOT = Path(__file__).resolve().parents[1]


class ArchiveAuditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=PROJECT_ROOT / "tests")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def make_zip(self, name="sample.zip", entries=()):
        path = self.root / name
        with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for entry_name, data in entries:
                archive.writestr(entry_name, data)
        return path

    def test_clean_zip_report(self):
        path = self.make_zip(entries=[("docs/readme.txt", b"hello")])
        report = audit_archive(path)
        self.assertEqual(report["format"], "zip")
        self.assertEqual(report["suspicious"], False)
        self.assertEqual(report["entries"][0]["type"], "file")
        self.assertEqual(report["entries"][0]["name"], "docs/readme.txt")

    def test_zip_parent_traversal_is_flagged(self):
        path = self.make_zip(entries=[("../escape.txt", b"bad")])
        item = audit_archive(path)["entries"][0]
        self.assertIn("parent_traversal", item["flags"])
        self.assertEqual(item["suspicious"], True)

    def test_zip_absolute_and_windows_drive_paths_are_flagged(self):
        path = self.make_zip(entries=[("/root.txt", b"a"), ("C:/drive.txt", b"b")])
        report = audit_archive(path)
        by_name = {item["name"]: item for item in report["entries"]}
        self.assertIn("absolute_path", by_name["/root.txt"]["flags"])
        self.assertIn("windows_drive_path", by_name["C:/drive.txt"]["flags"])

    def test_zip_symlink_is_flagged(self):
        path = self.root / "symlink.zip"
        info = zipfile.ZipInfo("link")
        info.create_system = 3
        info.external_attr = (stat.S_IFLNK | 0o777) << 16
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr(info, "target")
        item = audit_archive(path)["entries"][0]
        self.assertEqual(item["type"], "symlink")
        self.assertIn("symlink", item["flags"])

    def test_zip_high_compression_ratio_threshold(self):
        path = self.make_zip(entries=[("repeated.txt", b"A" * 10000)])
        item = audit_archive(path, max_ratio=2)["entries"][0]
        self.assertIn("high_compression_ratio", item["flags"])
        self.assertGreater(item["compression_ratio"], 2)

    def test_tar_symlink_and_hardlink_are_flagged(self):
        path = self.root / "links.tar"
        with tarfile.open(path, "w") as archive:
            data = b"payload"
            regular = tarfile.TarInfo("safe.txt"); regular.size = len(data); archive.addfile(regular, io.BytesIO(data))
            symlink = tarfile.TarInfo("sym"); symlink.type = tarfile.SYMTYPE; symlink.linkname = "../outside"; archive.addfile(symlink)
            hardlink = tarfile.TarInfo("hard"); hardlink.type = tarfile.LNKTYPE; hardlink.linkname = "safe.txt"; archive.addfile(hardlink)
        report = audit_archive(path)
        types = {item["name"]: item["type"] for item in report["entries"]}
        self.assertEqual(types["sym"], "symlink")
        self.assertEqual(types["hard"], "hardlink")
        self.assertIn("link_target_parent_traversal", next(item for item in report["entries"] if item["name"] == "sym")["flags"])

    def test_tar_gz_is_supported_without_extraction(self):
        path = self.root / "sample.tar.gz"
        with tarfile.open(path, "w:gz") as archive:
            data = b"contents"
            item = tarfile.TarInfo("file.txt"); item.size = len(data); archive.addfile(item, io.BytesIO(data))
        before = path.read_bytes()
        report = audit_archive(path)
        self.assertEqual(report["format"], "tar")
        self.assertEqual(report["entries"][0]["compression_ratio"], 1.0)
        self.assertEqual(path.read_bytes(), before)

    def test_corrupt_and_unsupported_archives_raise(self):
        corrupt = self.root / "broken.zip"; corrupt.write_bytes(b"not an archive")
        with self.assertRaises(ArchiveAuditError): audit_archive(corrupt)
        plain = self.root / "plain.txt"; plain.write_text("hello", encoding="utf-8")
        with self.assertRaises(ArchiveAuditError): audit_archive(plain)

    def test_empty_and_invalid_threshold(self):
        path = self.make_zip(entries=[])
        self.assertEqual(audit_archive(path)["entry_count"], 0)
        with self.assertRaises(ValueError): audit_archive(path, 0)
        with self.assertRaises(ValueError): audit_archive(path, float("nan"))

    def test_stable_json_and_cli_exit_status(self):
        path = self.make_zip(entries=[("../bad", b"x")])
        report = audit_archive(path)
        encoded = report_json(report)
        self.assertEqual(json.loads(encoded), report)
        result = subprocess.run([sys.executable, "-B", "-m", "archive_audit", str(path)], cwd=PROJECT_ROOT, text=True, capture_output=True)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(json.loads(result.stdout)["suspicious"], True)

    def test_cli_error_exit_two_and_help(self):
        missing = self.root / "missing.zip"
        result = subprocess.run([sys.executable, "-B", "-m", "archive_audit", str(missing)], cwd=PROJECT_ROOT, text=True, capture_output=True)
        self.assertEqual(result.returncode, 2)
        help_result = subprocess.run([sys.executable, "-B", "-m", "archive_audit", "--help"], cwd=PROJECT_ROOT, text=True, capture_output=True)
        self.assertEqual(help_result.returncode, 0)
        self.assertIn("--max-ratio", help_result.stdout)


if __name__ == "__main__":
    unittest.main()
