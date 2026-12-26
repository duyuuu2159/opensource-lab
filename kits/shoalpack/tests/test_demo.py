"""Recreate example commits in throwaway local repositories and exercise the CLI."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

from shoalpack import BundleError, verify
from shoalpack.demo import demo, EXAMPLES, COMMITS


def make_commit(folder, files):
    """Rebuild a root commit without relying on the user's Git config or time."""
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
    for who in ("AUTHOR", "COMMITTER"):
        env[f"GIT_{who}_NAME"] = "ShoalPack contributors"
        env[f"GIT_{who}_EMAIL"] = "example@shoalpack.invalid"
        env[f"GIT_{who}_DATE"] = "2026-01-01T00:00:00+00:00"

    def git(*args):
        r = subprocess.run(["git", "-c", "core.autocrlf=false", "-c", "core.filemode=false", *args],
                           cwd=folder, check=True, env=env, capture_output=True, timeout=15)
        return r.stdout.decode().strip()

    folder.mkdir()
    git("init", "-b", "main", "--object-format=sha1")
    for name, body in files.items():
        (folder / name).write_bytes(body.encode())
    git("add", ".")
    git("commit", "-m", "Add example")
    return git("rev-parse", "HEAD")


class DemoTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="口袋 示例 ")
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.out = self.folder / "tiny.zip"

    def test_demo_commit_ids_rebuild_from_the_supplied_source(self):
        for name, files in EXAMPLES.items():
            with self.subTest(project=name):
                self.assertEqual(make_commit(self.folder / name, files), COMMITS[name])

    def test_demo_is_repeatable(self):
        report = demo(self.out)
        self.assertEqual(verify(self.out), report)
        self.assertEqual(report["source_files"], 8)
        self.assertEqual([o["name"] for o in report["projects"]], sorted(EXAMPLES))
        other = self.folder / "other.zip"
        demo(other)
        self.assertEqual(self.out.read_bytes(), other.read_bytes())

    def test_demo_cli_and_example_programs(self):
        p = subprocess.run([sys.executable, "-B", "-m", "shoalpack", "demo", "-o", self.out],
                           check=True, capture_output=True, timeout=35)
        self.assertEqual(json.loads(p.stdout), verify(self.out))
        with ZipFile(self.out) as z:
            for name, script, args, expected in (
                ("minute-dial", "dial.py", ["3672"], "1:01:12"),
                ("pocket-bars", "bars.py", ["2", "4", "8"], "##### 2\n########## 4\n#################### 8"),
            ):
                src = z.read("sources/" + name + "/" + script)
                self.assertEqual(src, EXAMPLES[name][script].encode())
                f = self.folder / script
                f.write_bytes(src)
                run = subprocess.run([sys.executable, "-I", f, *args], text=True,
                                     check=True, capture_output=True, timeout=10)
                self.assertEqual(run.stdout.strip(), expected)

    def test_demo_never_overwrites(self):
        self.out.write_bytes(b"keep")
        with self.assertRaises(BundleError):
            demo(self.out)
        self.assertEqual(self.out.read_bytes(), b"keep")
        self.assertEqual(list(self.folder.iterdir()), [self.out])
