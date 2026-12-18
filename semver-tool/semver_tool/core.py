"""Parse, compare, sort, and bump strict SemVer 2.0.0 versions."""
from __future__ import annotations

from dataclasses import dataclass
from functools import cmp_to_key
import re
from typing import Iterable

_VERSION_RE = re.compile(
    r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)"
    r"(?:-([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?"
    r"(?:\+([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?$"
 )
_IDENTIFIER_RE = re.compile(r"^[0-9A-Za-z-]+$")


def _identifiers(value: str | None, *, prerelease: bool) -> tuple[str, ...]:
    if value is None:
        return ()
    identifiers = tuple(value.split("."))
    if not identifiers or any(not _IDENTIFIER_RE.fullmatch(item) for item in identifiers):
        raise ValueError("invalid SemVer identifier")
    if prerelease:
        for item in identifiers:
            if item.isascii() and item.isdigit() and len(item) > 1 and item.startswith("0"):
                raise ValueError(f"numeric prerelease identifier has a leading zero: {item}")
    return identifiers


@dataclass(frozen=True)
class Version:
    """A parsed SemVer version with its original valid metadata."""

    major: int
    minor: int
    patch: int
    prerelease: tuple[str, ...] = ()
    build: tuple[str, ...] = ()

    def __str__(self) -> str:
        value = f"{self.major}.{self.minor}.{self.patch}"
        if self.prerelease:
            value += "-" + ".".join(self.prerelease)
        if self.build:
            value += "+" + ".".join(self.build)
        return value


def parse(value: str) -> Version:
    """Parse exactly one SemVer 2.0.0 string or raise ValueError."""
    if not isinstance(value, str):
        raise TypeError("version must be a string")
    match = _VERSION_RE.fullmatch(value)
    if match is None:
        raise ValueError(f"invalid SemVer 2.0.0 version: {value!r}")
    major, minor, patch = (int(match.group(index)) for index in (1, 2, 3))
    prerelease = _identifiers(match.group(4), prerelease=True)
    build = _identifiers(match.group(5), prerelease=False)
    return Version(major, minor, patch, prerelease, build)


def _compare_identifiers(left: str, right: str) -> int:
    left_numeric = left.isascii() and left.isdigit()
    right_numeric = right.isascii() and right.isdigit()
    if left_numeric and right_numeric:
        left_number, right_number = int(left), int(right)
        return (left_number > right_number) - (left_number < right_number)
    if left_numeric != right_numeric:
        return -1 if left_numeric else 1
    return (left > right) - (left < right)


def compare(left: str | Version, right: str | Version) -> int:
    """Return -1, 0, or 1 according to SemVer precedence."""
    a = parse(left) if isinstance(left, str) else left
    b = parse(right) if isinstance(right, str) else right
    for first, second in zip((a.major, a.minor, a.patch), (b.major, b.minor, b.patch)):
        if first != second:
            return 1 if first > second else -1
    if not a.prerelease and not b.prerelease:
        return 0
    if not a.prerelease:
        return 1
    if not b.prerelease:
        return -1
    for first, second in zip(a.prerelease, b.prerelease):
        result = _compare_identifiers(first, second)
        if result:
            return result
    return (len(a.prerelease) > len(b.prerelease)) - (len(a.prerelease) < len(b.prerelease))


def sort_versions(values: Iterable[str]) -> list[str]:
    """Return stable ascending precedence order, retaining build metadata."""
    versions = [(value, parse(value)) for value in values]
    versions.sort(key=cmp_to_key(lambda left, right: compare(left[1], right[1])))
    return [value for value, _ in versions]


def bump(value: str, part: str, prerelease: str | None = None) -> str:
    """Increment one release component, optionally setting prerelease IDs."""
    version = parse(value)
    if part not in {"major", "minor", "patch"}:
        raise ValueError("part must be major, minor, or patch")
    if prerelease is not None:
        pre = _identifiers(prerelease, prerelease=True)
        if not pre:
            raise ValueError("prerelease identifier must not be empty")
    else:
        pre = ()
    if part == "major":
        major, minor, patch = version.major + 1, 0, 0
    elif part == "minor":
        major, minor, patch = version.major, version.minor + 1, 0
    else:
        major, minor, patch = version.major, version.minor, version.patch + 1
    return str(Version(major, minor, patch, pre, ()))
