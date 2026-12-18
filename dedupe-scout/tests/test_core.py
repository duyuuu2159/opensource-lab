import tempfile
import unittest
from pathlib import Path

from dedupe_scout.core import find_duplicates


class FindDuplicatesTests(unittest.TestCase):
    def test_groups_matching_files_deterministically(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "z.bin").write_bytes(b"same")
            (root / "a.bin").write_bytes(b"same")
            (root / "unique.bin").write_bytes(b"other")
            result = find_duplicates(root)
            self.assertEqual(len(result), 1)
            self.assertEqual(result[0]["files"], ["a.bin", "z.bin"])
            self.assertEqual(result[0]["size"], 4)

    def test_minimum_size_filters_files(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "a").write_bytes(b"x")
            (root / "b").write_bytes(b"x")
            self.assertEqual(find_duplicates(root, min_size=2), [])
            self.assertEqual(len(find_duplicates(root, min_size=1)), 1)

    def test_skips_symlink_files_when_supported(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "a").write_bytes(b"same")
            (root / "b").write_bytes(b"same")
            try:
                (root / "link").symlink_to(root / "a")
            except (OSError, NotImplementedError):
                self.skipTest("symlink creation is unavailable")
            self.assertEqual(find_duplicates(root)[0]["files"], ["a", "b"])

    def test_rejects_invalid_root_and_minimum(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(ValueError):
                find_duplicates(temp, min_size=-1)
            with self.assertRaises(NotADirectoryError):
                find_duplicates(Path(temp) / "missing")


if __name__ == "__main__":
    unittest.main()
