"""Find broken local targets in Markdown inline links."""

from __future__ import annotations

import os
import re
import string
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote, urlsplit


@dataclass(frozen=True)
class BrokenLink:
    source: str
    line: int
    target: str
    missing_target: str

    def as_dict(self) -> dict[str, str | int]:
        return {
            "source": self.source,
            "line": self.line,
            "target": self.target,
            "missing_target": self.missing_target,
        }


def _mask_code(text: str) -> str:
    """Mask fenced and inline code while preserving offsets and line endings."""
    chars = list(text)
    length = len(text)
    fence_char: str | None = None
    fence_size = 0
    line_start = 0

    while line_start < length:
        newline = text.find("\n", line_start)
        line_end = length if newline < 0 else newline
        line = text[line_start:line_end]
        if fence_char is not None:
            closer = re.match(rf"^ {{0,3}}{re.escape(fence_char)}{{{fence_size},}}[ \t]*$", line)
            for pos in range(line_start, line_end):
                chars[pos] = " "
            if closer:
                fence_char = None
            line_start = line_end + (newline >= 0)
            continue

        opener = re.match(r"^ {0,3}(`{3,}|~{3,})", line)
        if opener:
            run = opener.group(1)
            fence_char, fence_size = run[0], len(run)
            for pos in range(line_start, line_end):
                chars[pos] = " "
        line_start = line_end + (newline >= 0)

    masked = "".join(chars)
    index = 0
    while index < length:
        if masked[index] != "`":
            index += 1
            continue
        end = index
        while end < length and masked[end] == "`":
            end += 1
        run_size = end - index
        search = end
        close_start = -1
        while search < length:
            candidate = masked.find("`", search)
            if candidate < 0:
                break
            candidate_end = candidate
            while candidate_end < length and masked[candidate_end] == "`":
                candidate_end += 1
            if candidate_end - candidate == run_size:
                close_start = candidate
                break
            search = candidate_end
        if close_start < 0:
            index = end
            continue
        close_end = close_start + run_size
        for pos in range(index, close_end):
            if chars[pos] != "\n":
                chars[pos] = " "
        index = close_end
    return "".join(chars)


def _is_escaped(text: str, index: int) -> bool:
    backslashes = 0
    index -= 1
    while index >= 0 and text[index] == "\\":
        backslashes += 1
        index -= 1
    return backslashes % 2 == 1


def _matching_bracket(text: str, start: int) -> int | None:
    depth = 0
    index = start
    while index < len(text):
        char = text[index]
        if char == "\\":
            index += 2
            continue
        if char == "[":
            depth += 1
        elif char == "]":
            depth -= 1
            if depth == 0:
                return index
        index += 1
    return None


def _matching_paren(text: str, start: int) -> int | None:
    depth = 0
    quote: str | None = None
    index = start + 1
    while index < len(text):
        char = text[index]
        if char == "\\":
            index += 2
            continue
        if quote is not None:
            if char == quote:
                quote = None
            index += 1
            continue
        if char in ("'", '"') and index > start + 1 and text[index - 1].isspace():
            quote = char
        elif char == "(":
            depth += 1
        elif char == ")":
            if depth == 0:
                return index
            depth -= 1
        index += 1
    return None


def _destination(text: str, opening_paren: int) -> str | None:
    close = _matching_paren(text, opening_paren)
    if close is None:
        return None
    index = opening_paren + 1
    while index < close and text[index].isspace():
        index += 1
    if index >= close:
        return ""
    if text[index] == "<":
        start = index + 1
        index = start
        while index < close:
            if text[index] == "\\":
                index += 2
                continue
            if text[index] == ">":
                return text[start:index]
            if text[index] in "\r\n":
                return None
            index += 1
        return None

    start = index
    depth = 0
    while index < close:
        char = text[index]
        if char == "\\":
            index += 2
            continue
        if char == "(":
            depth += 1
        elif char == ")":
            if depth == 0:
                break
            depth -= 1
        elif char.isspace() and depth == 0:
            break
        index += 1
    return text[start:index]


def _inline_targets(text: str):
    masked = _mask_code(text)
    index = 0
    while index < len(masked):
        bracket = index
        if masked[index] == "!" and index + 1 < len(masked) and masked[index + 1] == "[" and not _is_escaped(masked, index):
            bracket = index + 1
        elif masked[index] != "[":
            index += 1
            continue
        if _is_escaped(masked, bracket):
            index += 1
            continue
        closing = _matching_bracket(masked, bracket)
        if closing is None or closing + 1 >= len(masked) or masked[closing + 1] != "(":
            index += 1
            continue
        target = _destination(text, closing + 1)
        if target is not None:
            yield index, target
        index = closing + 1


def _unescape_destination(target: str) -> str:
    result: list[str] = []
    index = 0
    while index < len(target):
        if target[index] == "\\" and index + 1 < len(target) and target[index + 1] in string.punctuation:
            result.append(target[index + 1])
            index += 2
        else:
            result.append(target[index])
            index += 1
    return "".join(result)


def _resolve_local_target(target: str, source: Path) -> Path | None:
    value = _unescape_destination(target).strip()
    if not value or value.startswith("#") or value.startswith("//"):
        return None

    windows_drive_path = bool(re.match(r"^[A-Za-z]:[\\/]", value))
    try:
        parsed = urlsplit(value)
    except ValueError:
        return None

    if windows_drive_path:
        path_part = re.split(r"[?#]", value, maxsplit=1)[0]
        path_part = unquote(path_part)
    elif parsed.scheme:
        if parsed.scheme.casefold() != "file" or (parsed.netloc and parsed.netloc.casefold() != "localhost"):
            return None
        path_part = unquote(parsed.path)
        if os.name == "nt" and re.match(r"^/[A-Za-z]:/", path_part):
            path_part = path_part[1:]
    else:
        path_part = unquote(parsed.path)
        if not path_part and parsed.query:
            return source

    if not path_part:
        return None
    candidate = Path(path_part)
    if not candidate.is_absolute():
        candidate = source.parent / candidate
    try:
        return candidate.resolve(strict=False)
    except (OSError, RuntimeError, ValueError):
        return candidate.absolute()


def _display_path(path: Path, root: Path) -> str:
    try:
        relative = os.path.relpath(path, root)
    except ValueError:
        relative = str(path)
    return Path(relative).as_posix()


def audit_path(path: str | os.PathLike[str]) -> list[BrokenLink]:
    """Audit one Markdown file or every .md file under a directory."""
    selected = Path(path).expanduser().resolve(strict=True)
    if selected.is_dir():
        root = selected
        sources = sorted((item for item in selected.rglob("*") if item.is_file() and item.suffix.casefold() == ".md"), key=lambda item: (item.as_posix().casefold(), item.as_posix()))
    else:
        root = selected.parent
        sources = [selected]

    findings: list[BrokenLink] = []
    for source in sources:
        if source.suffix.casefold() != ".md":
            continue
        content = source.read_text(encoding="utf-8", errors="replace")
        source_name = _display_path(source, root)
        for offset, target in _inline_targets(content):
            resolved = _resolve_local_target(target, source)
            if resolved is None:
                continue
            try:
                exists = resolved.exists()
            except (OSError, ValueError):
                exists = False
            if exists:
                continue
            line = content.count("\n", 0, offset) + 1
            findings.append(BrokenLink(source_name, line, target, _display_path(resolved, root)))

    findings.sort(key=lambda item: (item.source.casefold(), item.source, item.line, item.target, item.missing_target))
    return findings
