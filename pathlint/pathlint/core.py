"""Core linting and read-only directory scanning for pathlint."""

from __future__ import annotations

import os
import stat
import unicodedata
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Tuple, Union

__all__ = [
    "CODE_ORDER",
    "Finding",
    "ScanError",
    "ScanReport",
    "find_case_collisions",
    "lint_relative_path",
    "scan",
]

RESERVED_DEVICE_NAME = "reserved_device_name"
INVALID_CHARACTER = "invalid_character"
TRAILING_SPACE_OR_DOT = "trailing_space_or_dot"
EMPTY_COMPONENT = "empty_component"
COMPONENT_TOO_LONG = "component_too_long"
CASE_COLLISION = "case_collision"

CODE_ORDER: Tuple[str, ...] = (
    RESERVED_DEVICE_NAME,
    INVALID_CHARACTER,
    TRAILING_SPACE_OR_DOT,
    EMPTY_COMPONENT,
    COMPONENT_TOO_LONG,
    CASE_COLLISION,
)
_CODE_RANK = {code: index for index, code in enumerate(CODE_ORDER)}
_MAX_COMPONENT_LENGTH = 255
_IO_REPARSE_TAG_MOUNT_POINT = 0xA0000003
_INVALID_FILENAME_CHARACTERS = frozenset('<>:"|?*')
_RESERVED_DEVICE_STEMS = frozenset(
    ["con", "prn", "aux", "nul"]
    + [f"com{digit}" for digit in range(1, 10)]
    + [f"lpt{digit}" for digit in range(1, 10)]
)


@dataclass(frozen=True)
class Finding:
    """One portability finding for one path component."""

    code: str
    path: str
    component: str
    detail: str

    def to_dict(self) -> Dict[str, str]:
        """Return the stable JSON field order."""
        return {
            "code": self.code,
            "path": self.path,
            "component": self.component,
            "detail": self.detail,
        }


class ScanError(Exception):
    """The scan root is invalid or filesystem metadata could not be read."""


@dataclass(frozen=True)
class ScanReport:
    """Result of a scan; findings are a deterministic tuple."""

    scanned_dirs: int
    scanned_entries: int
    findings: Tuple[Finding, ...]

    def summary(self) -> Dict[str, object]:
        counts = {code: 0 for code in CODE_ORDER}
        for finding in self.findings:
            counts[finding.code] = counts.get(finding.code, 0) + 1
        return {"total": len(self.findings), "by_code": counts}

    def to_dict(self) -> Dict[str, object]:
        return {
            "scanned_dirs": self.scanned_dirs,
            "scanned_entries": self.scanned_entries,
            "findings": [finding.to_dict() for finding in self.findings],
            "summary": self.summary(),
        }


def _reserved_device(component: str) -> Optional[str]:
    # Win32 drops trailing spaces and periods, then ignores the first extension.
    trimmed = component.rstrip(" .")
    stem = trimmed.split(".", 1)[0]
    folded = stem.casefold()
    if folded in _RESERVED_DEVICE_STEMS:
        return folded.upper()
    return None


def _character_label(character: str) -> str:
    if character in _INVALID_FILENAME_CHARACTERS:
        return repr(character)
    return f"U+{ord(character):04X}"


def _utf8_length(text: str) -> int:
    try:
        return len(text.encode("utf-8", errors="surrogateescape"))
    except UnicodeEncodeError:
        return len(text.encode("utf-8", errors="surrogatepass"))


def _lint_component(component: str, path: str) -> List[Finding]:
    findings: List[Finding] = []

    reserved = _reserved_device(component)
    if reserved is not None:
        findings.append(
            Finding(
                RESERVED_DEVICE_NAME,
                path,
                component,
                f"matches Windows reserved device name {reserved!r}; extensions do not make it portable",
            )
        )

    offenders = sorted(
        {
            character
            for character in component
            if character in _INVALID_FILENAME_CHARACTERS
            or unicodedata.category(character) == "Cc"
        },
        key=ord,
    )
    if offenders:
        labels = ", ".join(_character_label(character) for character in offenders)
        findings.append(
            Finding(
                INVALID_CHARACTER,
                path,
                component,
                f"contains forbidden or control characters: {labels}",
            )
        )

    if component.endswith(" "):
        findings.append(
            Finding(
                TRAILING_SPACE_OR_DOT,
                path,
                component,
                "has a trailing space; Windows strips trailing spaces and periods",
            )
        )
    elif component.endswith("."):
        findings.append(
            Finding(
                TRAILING_SPACE_OR_DOT,
                path,
                component,
                "has a trailing period; Windows strips trailing spaces and periods",
            )
        )

    character_count = len(component)
    byte_count = _utf8_length(component)
    if character_count > _MAX_COMPONENT_LENGTH or byte_count > _MAX_COMPONENT_LENGTH:
        findings.append(
            Finding(
                COMPONENT_TOO_LONG,
                path,
                component,
                f"component is {character_count} characters and {byte_count} UTF-8 bytes; maximum is 255 of each",
            )
        )

    return findings


def lint_relative_path(relative_path: str) -> List[Finding]:
    """Lint every component of a relative path without touching the filesystem.

    Both slash and backslash are accepted as separators. The input is not
    normalized: empty segments, dot segments, and trailing separators are
    reported as written. Finding paths keep the original input string.
    """
    if not isinstance(relative_path, str):
        raise TypeError("relative_path must be a string")

    findings: List[Finding] = []
    components = relative_path.replace("\\", "/").split("/")
    for position, component in enumerate(components, start=1):
        if component == "":
            findings.append(
                Finding(
                    EMPTY_COMPONENT,
                    relative_path,
                    "",
                    f"empty path component at position {position}",
                )
            )
        else:
            findings.extend(_lint_component(component, relative_path))
    return findings


def find_case_collisions(names: Iterable[str], directory: str = "") -> List[Finding]:
    """Return one CASE_COLLISION finding for each entry in a conflicting group.

    Names are compared with Unicode casefold() within one directory. Duplicate
    spellings in the input are deduplicated. directory is a slash-separated
    relative directory, or empty for the scan root.
    """
    unique_names = sorted(set(names))
    groups: Dict[str, List[str]] = {}
    for name in unique_names:
        groups.setdefault(name.casefold(), []).append(name)

    prefix = directory.rstrip("/")
    findings: List[Finding] = []
    for members in sorted(groups.values(), key=lambda group: group[0]):
        if len(members) < 2:
            continue
        for name in members:
            others = [other for other in members if other != name]
            quoted = ", ".join(repr(other) for other in others)
            path = f"{prefix}/{name}" if prefix else name
            findings.append(
                Finding(
                    CASE_COLLISION,
                    path,
                    name,
                    f"case-insensitive collision with {quoted} in the same directory",
                )
            )
    return findings


def _is_junction_path(path: str, info: os.stat_result) -> bool:
    """Recognise Windows directory junctions, including on Python < 3.12."""
    junction_test = getattr(os.path, "isjunction", None)
    if junction_test is not None:
        return junction_test(path)
    return getattr(info, "st_reparse_tag", 0) == _IO_REPARSE_TAG_MOUNT_POINT


def _is_junction_entry(entry: os.DirEntry[str]) -> bool:
    junction_test = getattr(entry, "is_junction", None)
    if junction_test is not None:
        return junction_test()
    if os.name != "nt":
        return False
    info = entry.stat(follow_symlinks=False)
    return getattr(info, "st_reparse_tag", 0) == _IO_REPARSE_TAG_MOUNT_POINT


def _validate_max_depth(max_depth: Optional[int]) -> None:
    if max_depth is None:
        return
    if isinstance(max_depth, bool) or not isinstance(max_depth, int) or max_depth < 0:
        raise ValueError("max_depth must be a non-negative integer or None")


def scan(
    root: Union[str, os.PathLike[str]] = ".",
    max_depth: Optional[int] = None,
) -> ScanReport:
    """Scan a directory tree without modifying it or following links.

    The root is at depth 0 and its direct entries are at depth 1. Entries whose
    depth is at most max_depth are examined; directories at the limit are not
    opened. max_depth=None removes the limit. A root that is itself a symlink
    or junction is rejected. Symlinks and junctions below the root are counted
    and linted by name, but never opened or descended into.
    """
    _validate_max_depth(max_depth)
    root_text = os.fsdecode(os.fspath(root))

    try:
        root_stat = os.stat(root_text, follow_symlinks=False)
    except (OSError, ValueError) as exc:
        raise ScanError(f"cannot access scan root {root_text!r}: {exc}") from exc
    if stat.S_ISLNK(root_stat.st_mode):
        raise ScanError(f"scan root {root_text!r} is a symbolic link; links are not followed")
    try:
        root_is_junction = _is_junction_path(root_text, root_stat)
    except OSError as exc:
        raise ScanError(f"cannot inspect scan root {root_text!r}: {exc}") from exc
    if root_is_junction:
        raise ScanError(f"scan root {root_text!r} is a junction; links are not followed")
    if not stat.S_ISDIR(root_stat.st_mode):
        raise ScanError(f"scan root {root_text!r} is not a directory")

    scanned_dirs = 0
    scanned_entries = 0
    findings: List[Finding] = []
    stack: List[Tuple[str, str, int]] = [(root_text, "", 0)]

    while stack:
        directory, relative_dir, depth = stack.pop()
        if max_depth is not None and depth >= max_depth:
            continue
        try:
            with os.scandir(directory) as iterator:
                entries = sorted(iterator, key=lambda entry: entry.name)
        except OSError as exc:
            where = relative_dir or "."
            raise ScanError(f"cannot read directory {where!r}: {exc}") from exc

        scanned_dirs += 1
        scanned_entries += len(entries)
        local_names: List[str] = []
        child_directories: List[Tuple[str, str, int]] = []

        for entry in entries:
            name = entry.name
            local_names.append(name)
            relative_path = f"{relative_dir}/{name}" if relative_dir else name
            findings.extend(_lint_component(name, relative_path))

            try:
                is_link = entry.is_symlink()
                is_junction = False
                is_directory = False
                if not is_link:
                    is_junction = _is_junction_entry(entry)
                    if not is_junction:
                        is_directory = entry.is_dir(follow_symlinks=False)
            except OSError as exc:
                raise ScanError(f"cannot inspect entry {relative_path!r}: {exc}") from exc

            if is_directory and (max_depth is None or depth + 1 < max_depth):
                child_directories.append((entry.path, relative_path, depth + 1))

        findings.extend(find_case_collisions(local_names, relative_dir))
        stack.extend(reversed(child_directories))

    findings.sort(
        key=lambda item: (item.path, _CODE_RANK[item.code], item.component, item.detail)
    )
    return ScanReport(
        scanned_dirs=scanned_dirs,
        scanned_entries=scanned_entries,
        findings=tuple(findings),
    )
