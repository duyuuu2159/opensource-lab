import hashlib
import json
import stat
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo

from shoalpack import BundleError, build, compare, verify
from shoalpack.bundle import read_zip


class BundleTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.base = Path(work.name)
        self.out = self.base / "collection.zip"

    def archive(self, project="orchard", *, comment=b"b"*40, files=None, extra=None, filename=None,
                method=ZIP_DEFLATED):
        path = self.base / (filename or (project + ".zip"))
        with ZipFile(path, "w", compression=method) as z:
            z.comment = comment
            if files is None:
                files = {"README.md": "A source project", "LICENSE": "Test license",
                         "src/果园.py": b"print(3)\n"}
            for name, data in files.items():
                z.writestr(project + "/" + name, data)
            for name, data in (extra or {}).items():
                z.writestr(name, data)
        return path

    def alter(self, *, change=None, drop=None):
        path = self.base / "changed.zip"
        pending = dict(change or {})
        with ZipFile(self.out) as source, ZipFile(path, "w") as target:
            for item in source.infolist():
                if item.filename != drop:
                    target.writestr(item, pending.pop(item.filename, source.read(item)))
            for name, data in pending.items():
                target.writestr(name, data)
        return path

    def test_build_validate_unicode_and_architecture(self):
        report = build([self.archive()], self.out, "源码 · Offline")
        self.assertEqual(verify(self.out), report)
        self.assertEqual(report["sha256"], hashlib.sha256(self.out.read_bytes()).hexdigest())
        with ZipFile(self.out) as z:
            self.assertEqual(z.read("sources/orchard/src/果园.py"), b"print(3)\n")
            self.assertEqual(len(z.namelist()), 7)
            self.assertIn("源码 · Offline", z.read("index.html").decode())
            self.assertEqual(json.loads(z.read("MANIFEST.json"))["projects"][0]["files"], 3)

    def test_report_excludes_absolute_locations_and_archive_names(self):
        src = self.archive(filename="internal handoff.zip")
        build([src], self.out)
        with ZipFile(self.out) as z:
            for name in ("README.md", "index.html", "MANIFEST.json", "SHA256SUMS"):
                text = z.read(name).decode("utf-8")
                self.assertNotIn(str(self.base), text)
                self.assertNotIn(src.name, text)

    def test_metadata_complete_but_no_self_hash(self):
        build([self.archive("blue"), self.archive("red")], self.out)
        with ZipFile(self.out) as z:
            hashes = z.read("SHA256SUMS").decode().splitlines()
            self.assertEqual(len(hashes), len(z.infolist()) - 1)
            for line in hashes:
                check, name = line.split("  ", 1)
                self.assertNotEqual(name, "SHA256SUMS")
                self.assertEqual(hashlib.sha256(z.read(name)).hexdigest(), check)

    def test_order_timestamps_and_input_compression_do_not_change_the_build(self):
        a = self.archive("blue", method=ZIP_STORED)
        b = self.archive("amber")
        build([a, b], self.out)
        alt = self.base / "alternate.zip"
        build([b, self.archive("blue")], alt)
        self.assertEqual(self.out.read_bytes(), alt.read_bytes())
        with ZipFile(self.out) as z:
            self.assertEqual(z.namelist(), sorted(z.namelist()))
            self.assertTrue(all(i.date_time == (2000, 1, 1, 0, 0, 0) for i in z.infolist()))

    def test_two_projects_with_different_optional_features(self):
        src = self.archive(extra={"orchard/README.zh-CN.md": "例子",
                                  "orchard/.github/workflows/check.yml": "name: local"})
        result = build([src, self.archive("hotel")], self.out)
        self.assertEqual([p["chinese"] for p in result["projects"]], [False, True])
        self.assertEqual([p["ci"] for p in result["projects"]], [False, True])

    def test_executable_bits_survive_snapshot(self):
        src = self.archive()
        info = ZipInfo("orchard/tools/check.sh")
        info.create_system = 3
        info.external_attr = 0o100755 << 16
        with ZipFile(src, "a") as z:
            z.writestr(info, b"#!/bin/sh\nexit 0\n")
        build([src], self.out)
        with ZipFile(self.out) as z:
            self.assertEqual(z.getinfo("sources/" + info.filename).external_attr >> 16, 0o100755)

    def test_sha256_git_comment_is_supported(self):
        report = build([self.archive(comment=b"1"*64)], self.out)
        self.assertEqual(report["projects"][0]["commit"], "1"*64)

    def test_accepts_empty_source_files(self):
        src = self.archive(extra={"orchard/module/__init__.py": b""})
        self.assertEqual(build([src], self.out)["source_files"], 4)

    def test_rejects_truncated_or_absent_zip(self):
        path = self.base / "test.zip"
        with self.assertRaises(BundleError):
            verify(path)
        path.write_bytes(b"not a zip")
        with self.assertRaises(BundleError):
            build([path], self.out)
        self.assertFalse(self.out.exists())

    def test_rejects_multiple_top_level_directories(self):
        src = self.archive(extra={"extra/part.py": "oops"})
        with self.assertRaises(BundleError):
            build([src], self.out)

    def test_rejects_conflicting_project_names(self):
        src = self.archive()
        other = self.archive("Orchard", filename="duplicate.zip")
        with self.assertRaises(BundleError):
            build([src, other], self.out)

    def test_rejects_paths_which_cannot_be_portably_reproduced(self):
        for bad in ["../data", "C:/bad", "x:y", "aux.txt", "/a", "CON", ".Git/logs", "abc. ",
                    "aux", "a./q", ".env", "LPT2.txt", "node_modules/m", "e\u0301.txt",
                    "text\nfile", "a//b", "a\x1bb", "x" * 180]:
            with self.subTest(bad=bad), self.assertRaises(BundleError):
                build([self.archive(extra={"orchard/" + bad: "x"})], self.out)

    def test_backslash_filename_is_not_silently_converted(self):
        # zipfile on Windows normalizes backslashes while writing, so model the
        # original member name by changing the local and central names together.
        src = self.archive(extra={"orchard/back!slash": "data"})
        src.write_bytes(src.read_bytes().replace(b"back!slash", b"back\\slash"))
        with self.assertRaises(BundleError):
            build([src],self.out)

    def test_file_cannot_be_a_parent(self):
        for files in [{"orchard/q": "", "orchard/q/x": ""}, {"orchard/q/x": "", "orchard/q": ""}]:
            with self.assertRaises(BundleError):
                build([self.archive(extra=files)], self.out)

    def test_capitalization_of_each_directory_is_consistent(self):
        with self.assertRaises(BundleError):
            build([self.archive(extra={"orchard/SRC/file.txt": "alt"})], self.out)

    def test_too_many_or_no_inputs(self):
        for inputs in [[], [self.archive()] * 161]:
            with self.assertRaises(BundleError):
                build(inputs, self.out)

    def test_directory_entries_do_not_become_files(self):
        src = self.archive(extra={"orchard/": "", "orchard/src/": ""})
        self.assertEqual(build([src], self.out)["source_files"], 3)

    def test_refuses_linked_members(self):
        for kind in [stat.S_IFLNK, stat.S_IFIFO, stat.S_IFCHR]:
            src = self.archive()
            item = ZipInfo("orchard/item")
            item.create_system = 3
            item.external_attr = (kind | 0o777) << 16
            with ZipFile(src, "a") as z:
                z.writestr(item, b"other")
            with self.assertRaises(BundleError):
                build([src], self.out)

    def test_empty_license_or_missing_readme_is_not_ready(self):
        for files in [{"LICENSE": "ok"}, {"LICENSE": " ", "README.md": "read"}]:
            with self.assertRaises(BundleError):
                build([self.archive(files=files)], self.out)

    def test_commit_comment_is_required(self):
        for comment in [b"", b"f"*7, b"main", b"Z"*40, b"f"*41, b"1"*39+b"\xff"]:
            with self.assertRaises(BundleError):
                build([self.archive(comment=comment)], self.out)

    def test_output_never_overwrites(self):
        self.out.write_bytes(b"mine")
        with self.assertRaises(BundleError):
            build([self.archive()], self.out)
        self.assertEqual(self.out.read_bytes(), b"mine")

    def test_no_partial_output_after_link_failure(self):
        src = self.archive()
        with patch("shoalpack.bundle.os.link", side_effect=OSError("filesystem")), self.assertRaises(BundleError):
            build([src], self.out)
        self.assertFalse(self.out.exists())
        self.assertEqual(list(self.base.iterdir()), [src])

    def test_crc_and_expansion_limit(self):
        src = self.archive(method=ZIP_STORED)
        with self.assertRaises(BundleError):
            read_zip(src, limit=5)
        src.write_bytes(src.read_bytes().replace(b"print(3)", b"print(4)"))
        with self.assertRaisesRegex(BundleError, "CRC"):
            read_zip(src)

    def test_title_is_escaped_and_invalid_control_refused(self):
        src = self.archive()
        with self.assertRaises(BundleError):
            build([src], self.out, "one\ntwo")
        build([src], self.out, "Dawn <twilight> & *notes*")
        with ZipFile(self.out) as z:
            self.assertIn(b"Dawn &lt;twilight&gt; &amp;", z.read("index.html"))
            self.assertIn(b"\\*notes\\*", z.read("README.md"))

    def test_verify_distinguishes_malformed_metadata_from_altered_members(self):
        build([self.archive()], self.out)
        for key, data in {"MANIFEST.json": b"{", "SHA256SUMS": b"bad", "README.md": b"missing",
                          "sources/orchard/src/果园.py": b"other", "index.html": b"<p>new</p>"}.items():
            with self.subTest(key=key), self.assertRaises(BundleError):
                verify(self.alter(change={key:data}))

    def test_verify_detects_added_and_missing_items(self):
        build([self.archive()], self.out)
        with self.assertRaises(BundleError):
            verify(self.alter(change={"hello.txt": b"extra"}))
        for key in ["MANIFEST.json", "sources/orchard/LICENSE", "sources/orchard/src/果园.py"]:
            with self.assertRaises(BundleError):
                verify(self.alter(drop=key))

    def test_digest_supplied_by_caller(self):
        info = build([self.archive()], self.out)
        self.assertEqual(verify(self.out, info["sha256"].upper()), info)
        for bad in ["x", "ab"*32, ""]:
            with self.assertRaises(BundleError):
                verify(self.out, bad)

    def test_diff_handles_added_removed_changed_and_identical(self):
        build([self.archive(), self.archive("boat")], self.out)
        new = self.base / "new.zip"
        files = {"README.md":"A source project","LICENSE":"Test license","src/果园.py":"print(6)\n"}
        build([self.archive(files=files, comment=b"a"*40), self.archive("shell")], new)
        diff = compare(self.out, new)
        self.assertEqual(diff["added"], ["shell"])
        self.assertEqual(diff["removed"], ["boat"])
        self.assertEqual(diff["revised"], ["orchard"])
        self.assertEqual(diff["files_changed"], ["sources/orchard/src/果园.py"])
        self.assertEqual(len(diff["files_added"]), 3)
        self.assertEqual(len(diff["files_removed"]), 3)
        self.assertFalse(any(compare(self.out, self.out).values()))

    def test_renaming_the_collection_does_not_change_the_source_diff(self):
        src = self.archive()
        build([src], self.out)
        other = self.base / "other.zip"
        build([src], other, "Renamed")
        self.assertFalse(any(compare(self.out,other).values()))
