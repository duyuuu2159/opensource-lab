"""Inspect ZIP and TAR metadata without extracting archive members."""
from __future__ import annotations

import json
import math
import os
import re
import stat
import tarfile
from pathlib import Path, PurePosixPath, PureWindowsPath
import zipfile


class ArchiveAuditError(Exception):
    """Raised when an archive cannot be read as a supported format."""


_PATH_FLAG_ORDER = (
    "absolute_path",
    "parent_traversal",
    "windows_drive_path",
    "nul_byte",
    "symlink",
    "hardlink",
    "high_compression_ratio",
    "link_target_absolute_path",
    "link_target_parent_traversal",
    "link_target_windows_drive_path",
    "link_target_nul_byte",
)
_PATH_COMPONENTS = re.compile(r"[\\/]")


def _path_flags(value: str, prefix: str = "") -> set[str]:
    """Return suspicious path markers for POSIX and Windows spellings."""
    text = str(value)
    flags: set[str] = set()
    if "\x00" in text:
        flags.add(prefix + "nul_byte")
    if any(component == ".." for component in _PATH_COMPONENTS.split(text)):
        flags.add(prefix + "parent_traversal")
    windows = PureWindowsPath(text)
    if windows.drive:
        flags.add(prefix + "windows_drive_path")
    if PurePosixPath(text).is_absolute() or windows.is_absolute() or text.startswith(("/", "\\")):
        flags.add(prefix + "absolute_path")
    return flags


def _ordered_flags(flags: set[str]) -> list[str]:
    order = {name: index for index, name in enumerate(_PATH_FLAG_ORDER)}
    return sorted(flags, key=lambda name: (order.get(name, len(order)), name))


def _ratio(size: int, compressed_size: int | None) -> float | None:
    if compressed_size is None:
        return None
    if compressed_size == 0:
        return 1.0 if size == 0 else None
    return round(size / compressed_size, 6)


def _entry(name: str, entry_type: str, size: int, compressed_size: int | None, max_ratio: float, link_target: str | None = None, extra_flags: set[str] | None = None) -> dict[str, object]:
    ratio = _ratio(size, compressed_size)
    flags = _path_flags(name)
    if link_target is not None:
        flags.update(_path_flags(link_target, "link_target_"))
    if extra_flags:
        flags.update(extra_flags)
    if ratio is not None and ratio > max_ratio:
        flags.add("high_compression_ratio")
    elif ratio is None and size > 0 and compressed_size == 0:
        flags.add("high_compression_ratio")
    return {
        "compressed_size": compressed_size,
        "compression_ratio": ratio,
        "flags": _ordered_flags(flags),
        "link_target": link_target,
        "name": name,
        "size": int(size),
        "suspicious": bool(flags),
        "type": entry_type,
    }


def _audit_zip(path: Path, max_ratio: float) -> dict[str, object]:
    entries: list[dict[str, object]] = []
    try:
        with zipfile.ZipFile(path, "r") as archive:
            for info in archive.infolist():
                mode = (info.external_attr >> 16) & 0xFFFF
                is_link = info.create_system == 3 and stat.S_ISLNK(mode)
                if info.is_dir() or info.filename.endswith(("/", "\\")):
                    entry_type = "directory"
                elif is_link:
                    entry_type = "symlink"
                else:
                    entry_type = "file"
                extra = {"symlink"} if is_link else set()
                entries.append(_entry(info.filename, entry_type, info.file_size, info.compress_size, max_ratio, extra_flags=extra))
    except (OSError, RuntimeError, ValueError, zipfile.BadZipFile, zipfile.LargeZipFile) as exc:
        raise ArchiveAuditError("invalid or unreadable ZIP archive") from exc
    return {"archive": str(path), "format": "zip", "entries": entries}


def _tar_type(member: tarfile.TarInfo) -> tuple[str, str | None, set[str]]:
    if member.isdir():
        return "directory", None, set()
    if member.issym():
        return "symlink", member.linkname, {"symlink"}
    if member.islnk():
        return "hardlink", member.linkname, {"hardlink"}
    if member.isreg():
        return "file", None, set()
    return "other", member.linkname or None, set()


def _audit_tar(path: Path, max_ratio: float) -> dict[str, object]:
    entries: list[dict[str, object]] = []
    try:
        with tarfile.open(path, mode="r:*") as archive:
            for member in archive.getmembers():
                entry_type, link_target, extra = _tar_type(member)
                entries.append(_entry(member.name, entry_type, member.size, member.size if member.isreg() else 0, max_ratio, link_target, extra))
    except (OSError, EOFError, tarfile.TarError, ValueError) as exc:
        raise ArchiveAuditError("invalid or unreadable TAR archive") from exc
    return {"archive": str(path), "format": "tar", "entries": entries}


def audit_archive(path: str | os.PathLike[str], max_ratio: float = 100.0) -> dict[str, object]:
    """Audit archive metadata and return a deterministic JSON-ready report."""
    if not isinstance(max_ratio, (int, float)) or isinstance(max_ratio, bool) or not math.isfinite(float(max_ratio)) or max_ratio <= 0:
        raise ValueError("max_ratio must be a finite positive number")
    archive_path = Path(path).expanduser()
    try:
        if not archive_path.is_file():
            raise ArchiveAuditError("archive does not exist or is not a regular file")
    except OSError as exc:
        raise ArchiveAuditError("archive cannot be inspected") from exc
    if zipfile.is_zipfile(archive_path):
        report = _audit_zip(archive_path, float(max_ratio))
    else:
        try:
            report = _audit_tar(archive_path, float(max_ratio))
        except ArchiveAuditError as tar_error:
            raise ArchiveAuditError("unsupported or corrupt archive; expected ZIP or TAR") from tar_error
    entries = sorted(report["entries"], key=lambda item: (str(item["name"]).casefold(), str(item["name"]), str(item["type"])))
    report["entries"] = entries
    report["entry_count"] = len(entries)
    report["max_compression_ratio"] = float(max_ratio)
    report["suspicious_count"] = sum(1 for item in entries if item["suspicious"])
    report["suspicious"] = report["suspicious_count"] > 0
    return report


def report_json(report: dict[str, object]) -> str:
    return json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
