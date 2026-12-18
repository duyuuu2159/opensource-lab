import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from dirindex.core import build_manifest
from dirindex.__main__ import main


class BuildManifestTests(unittest.TestCase):
    def test_hashes_and_sorts_files(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "z.txt").write_bytes(b"z")
            (root / "a").mkdir()
            (root / "a" / "b.bin").write_bytes(b"data")
            result = build_manifest(root)
            self.assertEqual([item["path"] for item in result], ["a/b.bin", "z.txt"])
            self.assertEqual(result[0]["sha256"], hashlib.sha256(b"data").hexdigest())
            self.assertEqual(result[0]["size"], 4)

    def test_ignores_git_cache_and_symlinks(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / ".git").mkdir()
            (root / ".git" / "secret").write_text("x", encoding="utf-8")
            (root / "__pycache__").mkdir()
            (root / "__pycache__" / "cache.pyc").write_bytes(b"x")
            (root / "real.txt").write_text("ok", encoding="utf-8")
            try:
                (root / "link.txt").symlink_to(root / "real.txt")
            except (OSError, NotImplementedError):
                pass
            paths = [item["path"] for item in build_manifest(root)]
            self.assertEqual(paths, ["real.txt"])

    def test_output_file_is_excluded(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            output = root / "manifest.json"
            output.write_text("old", encoding="utf-8")
            self.assertEqual(build_manifest(root, output), [])
            self.assertEqual(main([str(root), "--output", str(output)]), 0)
            self.assertEqual(json.loads(output.read_text(encoding="utf-8")), [])


if __name__ == "__main__":
    unittest.main()
