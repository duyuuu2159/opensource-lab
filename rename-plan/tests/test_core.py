import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from rename_plan.core import plan_renames
from rename_plan.__main__ import main


class PlanRenamesTests(unittest.TestCase):
    def test_generates_preview_for_direct_files_only(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "alpha.txt").write_text("a", encoding="utf-8")
            (root / ".hidden").write_text("h", encoding="utf-8")
            (root / "subdir").mkdir()
            (root / "subdir" / "nested.txt").write_text("n", encoding="utf-8")
            plan = plan_renames(root, prefix="pre-", suffix="-x")
            self.assertEqual([item["source"] for item in plan], [".hidden", "alpha.txt"])
            self.assertEqual(plan[1]["destination"], "pre-alpha.txt-x")
            self.assertFalse(any(item["collision"] for item in plan))

    def test_detects_case_insensitive_existing_collision(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "a.txt").write_text("a", encoding="utf-8")
            (root / "PRE-A.TXT").write_text("existing", encoding="utf-8")
            plan = plan_renames(root, prefix="pre-")
            first = next(item for item in plan if item["source"] == "a.txt")
            self.assertTrue(first["collision"])

    def test_cli_does_not_change_files(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            file = root / "a.txt"
            file.write_bytes(b"keep")
            before = file.read_bytes()
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(main([str(root), "--prefix", "new-"]), 0)
            parsed = json.loads(output.getvalue())
            self.assertEqual(parsed[0]["destination"], "new-a.txt")
            self.assertEqual(file.read_bytes(), before)
            self.assertEqual(sorted(path.name for path in root.iterdir()), ["a.txt"])


if __name__ == "__main__":
    unittest.main()
