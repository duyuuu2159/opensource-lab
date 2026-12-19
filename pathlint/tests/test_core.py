from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from pathlint import (
    CASE_COLLISION,
    CODE_ORDER,
    COMPONENT_TOO_LONG,
    EMPTY_COMPONENT,
    INVALID_CHARACTER,
    RESERVED_DEVICE_NAME,
    TRAILING_SPACE_OR_DOT,
    Finding,
    ScanError,
    ScanReport,
    find_case_collisions,
    lint_relative_path,
    scan,
)

try:
    from .support import make_risky_file
except ImportError:  # discovery with -s tests imports test modules as top-level
    from support import make_risky_file


def codes_for(path: str) -> list[str]:
    return [finding.code for finding in lint_relative_path(path)]


def create_distinct_case_files(directory: Path, names: list[str]) -> None:
    """Create each spelling with O_EXCL, or raise unittest.SkipTest.

    On a case-insensitive filesystem the second spelling resolves to the first
    file and O_EXCL fails, so the caller skips instead of faking a collision.
    """
    for index, name in enumerate(names):
        target = directory / name
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
        try:
            descriptor = os.open(target, flags, 0o600)
        except FileExistsError:
            if index > 0:
                raise unittest.SkipTest("filesystem is case-insensitive") from None
            raise
        except OSError as exc:
            raise unittest.SkipTest(f"filesystem rejects spelling {name!r}: {exc}") from None
        try:
            os.write(descriptor, f"contents-{index}".encode("ascii"))
        finally:
            os.close(descriptor)


class PureLintTests(unittest.TestCase):
    def test_clean_relative_paths_have_no_findings(self) -> None:
        clean_paths = [
            "file.txt",
            "src/main.py",
            "docs/readme.md",
            "src\\win\\main.py",
            "console.txt",
            "COM10.log",
            "LPT0",
            "auxiliary",
            "nul_driver.c",
            "context.txt",
            "a+b,c;d=e[f]g@h#i$j%k&l(m)n~o!p^q`r's.txt",
            "leading-space.txt",
            "v1.2/dotted.name",
            "报告/最终版.docx",
            "café/résumé-😀.txt",
        ]
        for path in clean_paths:
            with self.subTest(path=path):
                self.assertEqual(lint_relative_path(path), [])
        self.assertEqual(find_case_collisions(["console.txt", "console.txt.bak", "auxiliary"]), [])
        self.assertEqual(CODE_ORDER, (
            RESERVED_DEVICE_NAME,
            INVALID_CHARACTER,
            TRAILING_SPACE_OR_DOT,
            EMPTY_COMPONENT,
            COMPONENT_TOO_LONG,
            CASE_COLLISION,
        ))

    def test_every_reserved_device_in_all_spellings(self) -> None:
        devices = ["CON", "PRN", "AUX", "NUL"]
        devices += [f"COM{number}" for number in range(1, 10)]
        devices += [f"LPT{number}" for number in range(1, 10)]
        self.assertEqual(len(devices), 22)
        for device in devices:
            variants = [
                device,
                device.lower(),
                device.capitalize(),
                device + ".txt",
                device.lower() + ".tar.gz",
                device + "   ",
                device.lower() + "...",
                device + ".log.",
            ]
            for candidate in variants:
                with self.subTest(candidate=candidate):
                    findings = lint_relative_path(candidate)
                    self.assertEqual(findings[0].code, RESERVED_DEVICE_NAME)
                    self.assertIn(device, findings[0].detail)
                    self.assertEqual(findings[0].component, candidate)
                    self.assertEqual(findings[0].path, candidate)

    def test_non_reserved_device_lookalikes_pass(self) -> None:
        for candidate in ["COM0", "COM10.txt", "LPT0.log", "LPT10", "CONS", "PRINTER", "AUXILIARY", ".con", "nul-driver"]:
            with self.subTest(candidate=candidate):
                self.assertEqual(codes_for(candidate), [])

    def test_each_forbidden_character_is_reported(self) -> None:
        for character in '<>:"|?*':
            with self.subTest(character=character):
                candidate = f"bad{character}name.txt"
                findings = lint_relative_path(candidate)
                self.assertEqual([finding.code for finding in findings], [INVALID_CHARACTER])
                self.assertIn(repr(character), findings[0].detail)
                self.assertEqual(findings[0].component, candidate)
                self.assertEqual(findings[0].path, candidate)
        multiple = lint_relative_path('a<b>c:d"e|f?g*h')
        self.assertEqual(len(multiple), 1)
        for character in '<>:"|?*':
            self.assertIn(repr(character), multiple[0].detail)

    def test_control_characters_are_reported_with_code_points(self) -> None:
        for character in ["\x00", "\x01", "\t", "\n", "\r", "\x1f", "\x7f", "\x85", "\x9f"]:
            with self.subTest(code_point=ord(character)):
                candidate = f"bad{character}name.txt"
                findings = lint_relative_path(candidate)
                self.assertEqual([finding.code for finding in findings], [INVALID_CHARACTER])
                self.assertIn(f"U+{ord(character):04X}", findings[0].detail)
        mixed = lint_relative_path("a\x01b?c\td")
        self.assertEqual(len(mixed), 1)
        for label in ["U+0001", "U+0009", repr("?")]:
            self.assertIn(label, mixed[0].detail)
        self.assertEqual(codes_for("café/中文/😀/naïve.txt"), [])

    def test_trailing_space_or_period(self) -> None:
        for candidate in ["name.", "name ", "name...", "name   ", "name. .", "name ."]:
            with self.subTest(candidate=candidate):
                findings = lint_relative_path(candidate)
                self.assertEqual([finding.code for finding in findings], [TRAILING_SPACE_OR_DOT])
                self.assertEqual(findings[0].component, candidate)
        self.assertIn("space", lint_relative_path("name ")[0].detail)
        self.assertIn("period", lint_relative_path("name.")[0].detail)
        self.assertEqual(codes_for("dir./file"), [TRAILING_SPACE_OR_DOT])
        self.assertEqual(codes_for("dir /file"), [TRAILING_SPACE_OR_DOT])
        self.assertEqual(codes_for("dir. /ok/file.txt"), [TRAILING_SPACE_OR_DOT])
        inner = lint_relative_path("dir./file.txt ")
        self.assertEqual([finding.code for finding in inner], [TRAILING_SPACE_OR_DOT, TRAILING_SPACE_OR_DOT])
        self.assertEqual([finding.component for finding in inner], ["dir.", "file.txt "])
        self.assertEqual(len(lint_relative_path("name... ")), 1)
        self.assertEqual(codes_for(" leading/dot.in.middle/name.txt"), [])

    def test_empty_components_are_reported_with_positions(self) -> None:
        cases = {
            "": [1],
            "/a": [1],
            "a/": [2],
            "a//b": [2],
            "a/b//": [3, 4],
            "a\\b": [],
            "a\\\\b": [2],
        }
        for candidate, positions in cases.items():
            with self.subTest(candidate=candidate):
                findings = lint_relative_path(candidate)
                self.assertEqual([finding.code for finding in findings], [EMPTY_COMPONENT] * len(positions))
                for finding, position in zip(findings, positions):
                    self.assertEqual(finding.path, candidate)
                    self.assertEqual(finding.component, "")
                    self.assertIn(f"position {position}", finding.detail)
        both = lint_relative_path("ok//and\\//end")
        self.assertEqual(len(both), 3)
        self.assertTrue(all(finding.code == EMPTY_COMPONENT for finding in both))

    def test_component_limits_use_characters_and_utf8_bytes(self) -> None:
        cases = [
            ("a" * 255, []),
            ("a" * 256, [COMPONENT_TOO_LONG]),
            ("中" * 85, []),
            ("中" * 86, [COMPONENT_TOO_LONG]),
            ("é" * 127, []),
            ("é" * 128, [COMPONENT_TOO_LONG]),
            ("😀" * 63, []),
            ("😀" * 64, [COMPONENT_TOO_LONG]),
            ("a" * 251 + "中中", [COMPONENT_TOO_LONG]),
        ]
        for candidate, expected in cases:
            with self.subTest(length=len(candidate), bytes=len(candidate.encode("utf-8"))):
                self.assertEqual(codes_for(candidate), expected)
        ascii_long = lint_relative_path("a" * 256)
        self.assertIn("256 characters and 256 UTF-8 bytes", ascii_long[0].detail)
        cjk_long = lint_relative_path("中" * 86)
        self.assertIn("86 characters and 258 UTF-8 bytes", cjk_long[0].detail)
        emoji_long = lint_relative_path("😀" * 64)
        self.assertIn("64 characters and 256 UTF-8 bytes", emoji_long[0].detail)
        self.assertEqual(codes_for("中" * 85 + "/" + "é" * 127), [])
        self.assertEqual(codes_for("ok/" + "a" * 256 + "/tail.txt"), [COMPONENT_TOO_LONG])

    def test_multiple_findings_keep_original_path_and_component(self) -> None:
        component = "con.?" + "a" * 253 + " "
        original = "clean-prefix/" + component + "/tail.txt"
        findings = lint_relative_path(original)
        self.assertEqual([finding.code for finding in findings], [
            RESERVED_DEVICE_NAME, INVALID_CHARACTER, TRAILING_SPACE_OR_DOT, COMPONENT_TOO_LONG,
        ])
        for finding in findings:
            self.assertIsInstance(finding, Finding)
            self.assertEqual(finding.path, original)
            self.assertTrue(finding.path.endswith("/tail.txt"))
            self.assertEqual(finding.component, component)
            self.assertIn(component, finding.path)
            self.assertNotIn("/", finding.component)
            self.assertTrue(finding.detail)
            self.assertEqual(list(finding.to_dict()), ["code", "path", "component", "detail"])
        mixed = lint_relative_path("CON.txt/bad?name./")
        self.assertEqual([finding.code for finding in mixed], [
            RESERVED_DEVICE_NAME, INVALID_CHARACTER, TRAILING_SPACE_OR_DOT, EMPTY_COMPONENT,
        ])
        self.assertEqual([finding.component for finding in mixed], ["CON.txt", "bad?name.", "bad?name.", ""])
        with self.assertRaises(TypeError):
            lint_relative_path(None)  # type: ignore[arg-type]

    def test_case_collision_groups_are_scoped_to_one_directory(self) -> None:
        names = ["README.md", "readme.MD", "ReadMe.md", "notes.txt", "Straße.txt", "STRASSE.TXT", "alpha", "ALPHA", "alpha"]
        findings = find_case_collisions(names, "docs/inner")
        self.assertEqual(len(findings), 7)
        self.assertTrue(all(finding.code == CASE_COLLISION for finding in findings))
        self.assertEqual({finding.path for finding in findings}, {
            "docs/inner/README.md", "docs/inner/readme.MD", "docs/inner/ReadMe.md",
            "docs/inner/Straße.txt", "docs/inner/STRASSE.TXT",
            "docs/inner/alpha", "docs/inner/ALPHA",
        })
        readme = [finding for finding in findings if finding.component == "readme.MD"]
        self.assertEqual(len(readme), 1)
        self.assertIn("'README.md'", readme[0].detail)
        self.assertIn("'ReadMe.md'", readme[0].detail)
        self.assertNotIn("notes.txt", readme[0].detail)
        self.assertEqual(find_case_collisions(["unique.txt", "Unique.txt.bak"]), [])
        self.assertEqual(find_case_collisions([]), [])
        again = find_case_collisions(names, "docs/inner")
        self.assertEqual(findings, again)
        root_findings = find_case_collisions(["Foo.txt", "foo.txt", "FOO.TXT"])
        self.assertEqual([finding.path for finding in root_findings], ["FOO.TXT", "Foo.txt", "foo.txt"])
        self.assertEqual(len(find_case_collisions(["Same.txt", "same.txt"], "one")), 2)
        self.assertEqual(find_case_collisions(["same.txt", "same.txt"]), [])


class TemporaryDirectoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self._temporary = tempfile.TemporaryDirectory(prefix="pathlint-test-")
        self.addCleanup(self._temporary.cleanup)
        self.base = Path(self._temporary.name)
        self.root = self.base / "root"
        self.root.mkdir()

    def _write(self, relative: str, content: str = "x") -> Path:
        target = self.root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return target

    def test_clean_nested_tree_counts_and_is_read_only(self) -> None:
        self._write("README.md", "readme")
        self._write("src/main.py", "main")
        self._write("src/pkg/util.py", "util")
        self._write("src/pkg/data.bin", "data")
        self._write("docs/guide.txt", "guide")
        (self.root / "empty").mkdir()

        def snapshot():
            return sorted(
                (str(path.relative_to(self.root)), path.is_dir(), path.stat().st_size, path.stat().st_mtime_ns, None if path.is_dir() else path.read_bytes())
                for path in self.root.rglob("*")
            )

        before = snapshot()
        report = scan(self.root)
        after = snapshot()
        self.assertEqual(report.to_dict(), {
            "scanned_dirs": 5,
            "scanned_entries": 9,
            "findings": [],
            "summary": {
                "total": 0,
                "by_code": {code: 0 for code in CODE_ORDER},
            },
        })
        self.assertEqual(before, after)
        self.assertEqual(scan(str(self.root)), report)
        self.assertEqual(scan(os.fspath(self.root)), report)

    def test_max_depth_controls_which_directories_are_opened(self) -> None:
        self._write("top.txt")
        self._write("a/a.txt")
        self._write("a/b/b.txt")
        self._write("a/b/c/c.txt")
        expected = {
            0: (0, 0),
            1: (1, 2),
            2: (2, 4),
            3: (3, 6),
            4: (4, 7),
            5: (4, 7),
        }
        for depth, (directories, entries) in expected.items():
            with self.subTest(max_depth=depth):
                report = scan(self.root, max_depth=depth)
                self.assertEqual((report.scanned_dirs, report.scanned_entries), (directories, entries))
                self.assertEqual(report.findings, ())
        full = scan(self.root, max_depth=None)
        self.assertEqual((full.scanned_dirs, full.scanned_entries), (4, 7))
        self.assertEqual(scan(self.root, max_depth=100), full)

    def test_max_depth_limits_finding_visibility(self) -> None:
        deepest = self.root / "a" / "b" / "c"
        deepest.mkdir(parents=True)
        risky_name, expected_code = make_risky_file(deepest)
        shallow = self._write("a/ok-name.txt")
        self.assertEqual(shallow.read_text(encoding="utf-8"), "x")
        self.assertEqual(scan(self.root, max_depth=3).findings, ())
        report = scan(self.root, max_depth=4)
        self.assertEqual(len(report.findings), 1)
        self.assertEqual(report.findings[0].code, expected_code)
        self.assertEqual(report.findings[0].path, "a/b/c/" + risky_name)
        self.assertEqual(report.findings[0].component, risky_name)
        self.assertEqual((report.scanned_dirs, report.scanned_entries), (4, 5))
        self.assertEqual(scan(self.root, max_depth=0).findings, ())

    def test_real_directory_case_collisions(self) -> None:
        docs = self.root / "docs"
        docs.mkdir()
        names = ["Report.txt", "report.txt", "REPORT.TXT"]
        create_distinct_case_files(docs, names)
        for index, name in enumerate(names):
            self.assertEqual((docs / name).read_text(encoding="ascii"), f"contents-{index}")

        # Same spellings in unrelated directories must not collide with each other.
        self._write("one/Same.txt", "one")
        self._write("two/Same.txt", "two")
        self._write("report.txt", "root-level lone spelling")

        report = scan(self.root)
        self.assertEqual([finding.code for finding in report.findings], [CASE_COLLISION] * 3)
        self.assertEqual({finding.path for finding in report.findings}, {f"docs/{name}" for name in names})
        self.assertEqual({finding.component for finding in report.findings}, set(names))
        for finding in report.findings:
            self.assertIn("docs/", finding.path)
            others = [name for name in names if name != finding.component]
            for other in others:
                self.assertIn(repr(other), finding.detail)
        summary = report.summary()
        self.assertEqual(summary["total"], 3)
        self.assertEqual(summary["by_code"][CASE_COLLISION], 3)
        self.assertEqual(summary["by_code"][RESERVED_DEVICE_NAME], 0)
        self.assertEqual((report.scanned_dirs, report.scanned_entries), (4, 9))
        for index, name in enumerate(names):
            self.assertEqual((docs / name).read_text(encoding="ascii"), f"contents-{index}")
        self.assertEqual(scan(self.root).to_dict(), report.to_dict())

    def test_symlink_to_directory_is_not_followed(self) -> None:
        outside = self.base / "outside"
        outside.mkdir()
        (outside / "outside.txt").write_text("outside the scan root", encoding="utf-8")
        (outside / "nested").mkdir()
        (outside / "nested" / "deep.txt").write_text("deep outside", encoding="utf-8")
        self._write("ok.txt", "inside")
        link = self.root / "linked"
        try:
            os.symlink(outside, link, target_is_directory=True)
        except (OSError, NotImplementedError, AttributeError) as exc:
            self.skipTest(f"directory symlinks are not available here: {exc}")
        if not link.is_symlink():
            self.skipTest("created link is not reported as a symlink")

        # The unlinked target has more entries than the symlink itself.
        target_report = scan(outside)
        self.assertEqual((target_report.scanned_dirs, target_report.scanned_entries), (2, 3))
        report = scan(self.root)
        self.assertEqual(report.findings, ())
        self.assertEqual((report.scanned_dirs, report.scanned_entries), (1, 2))
        self.assertEqual(scan(self.root, max_depth=None), report)
        self.assertEqual(scan(self.root, max_depth=5), report)
        self.assertTrue(link.is_symlink())
        self.assertEqual((outside / "outside.txt").read_text(encoding="utf-8"), "outside the scan root")

    def test_symlink_root_is_rejected(self) -> None:
        self._write("inside.txt")
        alias = self.base / "alias"
        try:
            os.symlink(self.root, alias, target_is_directory=True)
        except (OSError, NotImplementedError, AttributeError) as exc:
            self.skipTest(f"directory symlinks are not available here: {exc}")
        if not alias.is_symlink():
            self.skipTest("created link is not reported as a symlink")
        with self.assertRaises(ScanError):
            scan(alias)

    def test_invalid_roots_and_depth_arguments(self) -> None:
        missing = self.base / "does-not-exist"
        with self.assertRaises(ScanError):
            scan(missing)
        with self.assertRaises(ScanError):
            scan(missing, max_depth=0)
        regular = self._write("plain.txt")
        with self.assertRaises(ScanError):
            scan(regular)
        for invalid in [-1, -100, True, False, "1", 1.0, 1.5]:
            with self.subTest(max_depth=invalid):
                with self.assertRaises(ValueError):
                    scan(self.root, max_depth=invalid)  # type: ignore[arg-type]

    def test_read_error_is_reported_as_scan_error(self) -> None:
        import errno
        from unittest import mock

        original_scandir = os.scandir
        failure = PermissionError(errno.EACCES, "simulated denial", str(self.root))

        def deny(path):
            if os.fspath(path) == os.fspath(self.root):
                raise failure
            return original_scandir(path)

        with mock.patch("pathlint.core.os.scandir", side_effect=deny):
            with self.assertRaises(ScanError) as caught:
                scan(self.root)
        self.assertIn("cannot read directory", str(caught.exception))
        self.assertEqual(scan(self.root).findings, ())

    def test_report_summary_tallies_every_code(self) -> None:
        findings = (
            Finding(RESERVED_DEVICE_NAME, "a/CON.txt", "CON.txt", "sample"),
            Finding(INVALID_CHARACTER, "b?.txt", "b?.txt", "sample"),
            Finding(INVALID_CHARACTER, "c<.txt", "c<.txt", "sample"),
            Finding(TRAILING_SPACE_OR_DOT, "d./x", "d.", "sample"),
            Finding(COMPONENT_TOO_LONG, "e" * 256, "e" * 256, "sample"),
            Finding(EMPTY_COMPONENT, "a//b", "", "sample"),
            Finding(CASE_COLLISION, "d/x", "x", "sample"),
        )
        report = ScanReport(scanned_dirs=3, scanned_entries=11, findings=findings)
        summary = report.summary()
        self.assertEqual(summary["total"], 7)
        self.assertEqual(summary["by_code"], {
            RESERVED_DEVICE_NAME: 1,
            INVALID_CHARACTER: 2,
            TRAILING_SPACE_OR_DOT: 1,
            EMPTY_COMPONENT: 1,
            COMPONENT_TOO_LONG: 1,
            CASE_COLLISION: 1,
        })
        self.assertEqual(sum(summary["by_code"].values()), summary["total"])
