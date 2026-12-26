import unittest

from shoalpack.cli import diagnostic, summary
from shoalpack.bundle import BundleError


class ChineseOutput(unittest.TestCase):
    def test_verify(self):
        result = dict(projects=[{"chinese": True}, {"chinese": False}], source_files=6, source_bytes=2010)
        self.assertIn("2,010 字节，含中文说明 1/2", summary("verify", result))

    def test_diff(self):
        data = {k: [] for k in ("added", "removed", "revised", "files_added", "files_removed", "files_changed")}
        self.assertIn("一致", summary("diff", data))
        data["files_changed"].append("a.py")
        self.assertIn("修改 1", summary("diff", data))

    def test_diagnostic(self):
        self.assertIn("SHA-256", diagnostic(BundleError("Collection checksum mismatch")))
        self.assertIn("新文件名", diagnostic(BundleError("Output already exists")))
        self.assertIn("reason", diagnostic(BundleError("reason")))
