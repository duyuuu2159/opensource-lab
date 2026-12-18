import json
import hashlib
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from hashledger.core import create_manifest, verify_document, verify_manifest

PROJECT_ROOT = Path(__file__).resolve().parents[1]


class HashLedgerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "tree"
        self.root.mkdir()
        (self.root / "a.txt").write_bytes(b"alpha")
        (self.root / "nested").mkdir()
        (self.root / "nested" / "b.bin").write_bytes(b"beta")

    def test_create_manifest_hashes_sorted_paths(self):
        manifest = create_manifest(self.root)
        self.assertEqual([item["path"] for item in manifest["files"]], ["a.txt", "nested/b.bin"])
        self.assertEqual(manifest["files"][0]["sha256"], hashlib.sha256(b"alpha").hexdigest())

    def test_output_file_is_excluded(self):
        output = self.root / "manifest.json"
        create_manifest(self.root, output)
        self.assertNotIn("manifest.json", [item["path"] for item in create_manifest(self.root, output)["files"]])

    def test_git_directory_is_excluded(self):
        (self.root / ".git").mkdir()
        (self.root / ".git" / "config").write_text("secret", encoding="utf-8")
        self.assertNotIn(".git/config", [item["path"] for item in create_manifest(self.root)["files"]])

    def test_verify_all_files_unchanged(self):
        manifest_path = self.root.parent / "ledger.json"
        manifest_path.write_text(json.dumps(create_manifest(self.root)), encoding="utf-8")
        self.assertEqual(verify_manifest(self.root, manifest_path)["summary"]["ok"], 2)

    def test_changed_file_is_reported(self):
        document = create_manifest(self.root)
        (self.root / "a.txt").write_bytes(b"changed")
        report = verify_document(self.root, document)
        self.assertEqual(report["summary"]["changed"], 1)

    def test_missing_file_is_reported(self):
        document = create_manifest(self.root)
        (self.root / "a.txt").unlink()
        self.assertEqual(verify_document(self.root, document)["summary"]["missing"], 1)

    def test_symlink_is_skipped_when_available(self):
        try:
            (self.root / "link").symlink_to(self.root / "a.txt")
        except (OSError, NotImplementedError):
            self.skipTest("symlink creation unavailable")
        self.assertNotIn("link", [item["path"] for item in create_manifest(self.root)["files"]])

    def test_path_traversal_is_rejected(self):
        doc = {"version": 1, "files": [{"path": "../outside", "size": 0, "sha256": "0" * 64}]}
        with self.assertRaises(ValueError):
            verify_document(self.root, doc)

    def test_absolute_and_backslash_paths_are_rejected(self):
        for path in ("C:/outside", "a\\b"):
            doc = {"version": 1, "files": [{"path": path, "size": 0, "sha256": "0" * 64}]}
            with self.subTest(path=path), self.assertRaises(ValueError):
                verify_document(self.root, doc)

    def test_duplicate_paths_and_bad_hash_are_rejected(self):
        item = {"path": "a.txt", "size": 1, "sha256": "0" * 64}
        with self.assertRaises(ValueError):
            verify_document(self.root, {"version": 1, "files": [item, dict(item)]})
        invalid = dict(item, sha256="z" * 64)
        with self.assertRaises(ValueError):
            verify_document(self.root, {"version": 1, "files": [invalid]})

    def test_duplicate_json_keys_are_rejected(self):
        manifest = self.root.parent / "bad.json"
        manifest.write_text('{"version":1,"version":1,"files":[]}', encoding="utf-8")
        with self.assertRaises(ValueError):
            verify_manifest(self.root, manifest)

    def test_cli_create_and_verify(self):
        manifest = self.root.parent / "cli.json"
        created = subprocess.run([sys.executable, "-B", "-m", "hashledger", "create", str(self.root), "--output", str(manifest)], cwd=PROJECT_ROOT, text=True, capture_output=True)
        self.assertEqual(created.returncode, 0, created.stderr)
        verified = subprocess.run([sys.executable, "-B", "-m", "hashledger", "verify", str(self.root), str(manifest)], cwd=PROJECT_ROOT, text=True, capture_output=True)
        self.assertEqual(verified.returncode, 0, verified.stderr)
        self.assertEqual(json.loads(verified.stdout)["summary"]["ok"], 2)

    def test_cli_help(self):
        result = subprocess.run([sys.executable, "-B", "-m", "hashledger", "--help"], cwd=PROJECT_ROOT, text=True, capture_output=True)
        self.assertEqual(result.returncode, 0)
        self.assertIn("create", result.stdout)


if __name__ == "__main__":
    unittest.main()
