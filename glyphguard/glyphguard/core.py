"""Heuristic Unicode confusable and invisible-control screening for text."""
from __future__ import annotations

import argparse
import ipaddress
import json
import re
import sys
import unicodedata
from pathlib import Path
from urllib.parse import urlsplit

__version__ = "1.0.0"
TOOL_NAME = "glyphguard"

CODES = (
    "bidi_control",
    "fullwidth_ascii",
    "homoglyph",
    "mixed_script",
    "non_ascii_digit",
    "punycode",
    "zero_width",
)

ZERO_WIDTH: dict[int, str] = {
    0x200B: "ZERO WIDTH SPACE",
    0x200C: "ZERO WIDTH NON-JOINER",
    0x200D: "ZERO WIDTH JOINER",
    0x2060: "WORD JOINER",
    0xFEFF: "ZERO WIDTH NO-BREAK SPACE / BOM",
}

BIDI_CONTROLS: dict[int, str] = {
    0x202A: "LEFT-TO-RIGHT EMBEDDING",
    0x202B: "RIGHT-TO-LEFT EMBEDDING",
    0x202C: "POP DIRECTIONAL FORMATTING",
    0x202D: "LEFT-TO-RIGHT OVERRIDE",
    0x202E: "RIGHT-TO-LEFT OVERRIDE",
    0x2066: "LEFT-TO-RIGHT ISOLATE",
    0x2067: "RIGHT-TO-LEFT ISOLATE",
    0x2068: "FIRST STRONG ISOLATE",
    0x2069: "POP DIRECTIONAL ISOLATE",
}

# These are deliberately small, explicit inventories. They are not an
# exhaustive Unicode homoglyph table.
CYRILLIC_HOMOGLYPHS = {
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "у": "y", "х": "x", "і": "i", "ј": "j", "ѕ": "s",
    "А": "A", "В": "B", "Е": "E", "К": "K", "М": "M", "Н": "H", "О": "O", "Р": "P", "С": "C", "Т": "T", "У": "Y", "Х": "X", "І": "I", "Ј": "J", "Ѕ": "S",
}
GREEK_HOMOGLYPHS = {
    "α": "a", "ε": "e", "ι": "i", "κ": "k", "ν": "v", "ο": "o", "ρ": "p", "τ": "t", "υ": "u", "χ": "x", "ϲ": "c", "ϳ": "j",
    "Α": "A", "Β": "B", "Ε": "E", "Ζ": "Z", "Η": "H", "Ι": "I", "Κ": "K", "Μ": "M", "Ν": "N", "Ο": "O", "Ρ": "P", "Τ": "T", "Υ": "Y", "Χ": "X", "Ϲ": "C",
}
HOMOGLYPHS: dict[str, tuple[str, str]] = {
    **{char: ("Cyrillic", latin) for char, latin in CYRILLIC_HOMOGLYPHS.items()},
    **{char: ("Greek", latin) for char, latin in GREEK_HOMOGLYPHS.items()},
}

_PUNYCODE_LABEL = re.compile(
    r"(?<![A-Za-z0-9_-])xn--[A-Za-z0-9-]+(?![A-Za-z0-9_-])",
    re.IGNORECASE,
)
_ASCII_LABEL = re.compile(r"^[A-Za-z0-9-]+$")


class InputError(Exception):
    """Invalid caller input or unreadable data (CLI exit code 2)."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def _codepoint(char: str) -> str:
    return f"U+{ord(char):04X}"


def _positions(text: str) -> list[tuple[int, int]]:
    """Return 1-based (line, column) for every code point in text.

    Columns count Unicode code points, including combining marks. LF, CRLF,
    and a lone CR each start a new line. Tabs count as one code point.
    """
    result: list[tuple[int, int]] = []
    line = 1
    column = 1
    previous_was_cr = False
    for char in text:
        result.append((line, column))
        if char == "\n":
            if previous_was_cr:
                previous_was_cr = False
            else:
                line += 1
            column = 1
        elif char == "\r":
            line += 1
            column = 1
            previous_was_cr = True
        else:
            column += 1
            previous_was_cr = False
    return result


def _finding(
    code: str,
    line: int,
    column: int,
    offset: int,
    token: str,
    codepoint: str,
    explanation: str,
    decoded: str | None = None,
) -> dict[str, object]:
    return {
        "code": code,
        "line": line,
        "column": column,
        "offset": offset,
        "token": token,
        "codepoint": codepoint,
        "explanation": explanation,
        "decoded": decoded,
    }


def _is_word_char(char: str) -> bool:
    category = unicodedata.category(char)
    return category[0] in {"L", "N", "M"} or char == "_"


def _is_format_char(char: str) -> bool:
    return unicodedata.category(char) == "Cf"


def _script_of(char: str) -> str | None:
    if not unicodedata.category(char).startswith("L"):
        return None
    name = unicodedata.name(char, "")
    if "LATIN" in name:
        return "Latin"
    if "CYRILLIC" in name:
        return "Cyrillic"
    if "GREEK" in name:
        return "Greek"
    return None


def _scan_characters(text: str, positions: list[tuple[int, int]]) -> list[dict[str, object]]:
    findings: list[dict[str, object]] = []
    for offset, char in enumerate(text):
        line, column = positions[offset]
        codepoint = _codepoint(char)
        value = ord(char)

        if value in ZERO_WIDTH:
            findings.append(_finding(
                "zero_width", line, column, offset, char, codepoint,
                f"invisible zero-width character {codepoint} ({ZERO_WIDTH[value]})",
            ))
        elif value in BIDI_CONTROLS:
            findings.append(_finding(
                "bidi_control", line, column, offset, char, codepoint,
                f"bidirectional control character {codepoint} ({BIDI_CONTROLS[value]})",
            ))

        if char in HOMOGLYPHS:
            script, latin = HOMOGLYPHS[char]
            findings.append(_finding(
                "homoglyph", line, column, offset, char, codepoint,
                f"{script} character {char!r} ({codepoint}) resembles Latin {latin!r}; heuristic homoglyph inventory, not exhaustive",
            ))

        if 0xFF01 <= value <= 0xFF5E:
            ascii_char = chr(value - 0xFEE0)
            findings.append(_finding(
                "fullwidth_ascii", line, column, offset, char, codepoint,
                f"fullwidth ASCII {char!r} ({codepoint}) corresponds to ASCII {ascii_char!r}",
            ))

        if value > 0x7F and unicodedata.category(char) == "Nd":
            digit_value = unicodedata.digit(char, None)
            suffix = f" with decimal value {digit_value}" if digit_value is not None else ""
            findings.append(_finding(
                "non_ascii_digit", line, column, offset, char, codepoint,
                f"non-ASCII decimal digit {char!r}{suffix}; normalize digits before comparing identifiers",
            ))

    return findings


def _scan_mixed_script(text: str, positions: list[tuple[int, int]]) -> list[dict[str, object]]:
    findings: list[dict[str, object]] = []
    length = len(text)
    index = 0
    while index < length:
        if not _is_word_char(text[index]):
            index += 1
            continue

        start = index
        scripts: set[str] = set()
        first_non_latin: tuple[int, str, str] | None = None
        while index < length and (_is_word_char(text[index]) or _is_format_char(text[index])):
            char = text[index]
            if _is_word_char(char):
                script = _script_of(char)
                if script is not None:
                    scripts.add(script)
                    if script in {"Cyrillic", "Greek"} and first_non_latin is None:
                        first_non_latin = (index, char, script)
            index += 1

        if "Latin" in scripts and ({"Cyrillic", "Greek"} & scripts) and first_non_latin is not None:
            line, column = positions[start]
            mixed = sorted(scripts & {"Latin", "Cyrillic", "Greek"})
            first_index, first_char, _ = first_non_latin
            findings.append(_finding(
                "mixed_script", line, column, start, text[start:index], _codepoint(first_char),
                f"token mixes scripts ({', '.join(mixed)}); Latin letters alongside Cyrillic or Greek can visually imitate an ordinary word",
            ))

    return findings


def decode_punycode_label(label: str) -> str:
    """Decode one xn-- label locally with Python's built-in IDNA codec."""
    if not isinstance(label, str) or not label:
        raise ValueError("Punycode label must be a non-empty string")
    if not label.isascii():
        raise ValueError("Punycode label must be ASCII")
    if label[:4].lower() != "xn--":
        raise ValueError("label does not start with xn--")
    if len(label) <= 4:
        raise ValueError("Punycode label has an empty payload")
    candidate = "xn--" + label[4:].lower()
    decoded = candidate.encode("ascii").decode("idna")
    if not decoded:
        raise ValueError("Punycode label decoded to an empty string")
    return decoded


def _scan_punycode(
    text: str,
    positions: list[tuple[int, int]],
    strict_punycode: bool,
) -> list[dict[str, object]]:
    findings: list[dict[str, object]] = []
    for match in _PUNYCODE_LABEL.finditer(text):
        label = match.group(0)
        start = match.start()
        line, column = positions[start]
        try:
            decoded = decode_punycode_label(label)
        except (UnicodeError, ValueError) as exc:
            if strict_punycode:
                raise InputError("invalid_punycode", "domain contains an invalid Punycode label") from exc
            findings.append(_finding(
                "punycode", line, column, start, label, _codepoint(label[0]),
                "Punycode label could not be decoded locally; treat it as suspicious",
            ))
            continue

        first_non_ascii = next((char for char in decoded if ord(char) > 0x7F), label[0])
        findings.append(_finding(
            "punycode", line, column, start, label, _codepoint(first_non_ascii),
            f"Punycode label decodes locally to {decoded!r}; inspect the decoded spelling. No DNS or HTTP request was made.",
            decoded,
        ))
    return findings


def scan_text(
    text: str,
    *,
    source: str = "text",
    strict_punycode: bool = False,
) -> dict[str, object]:
    """Screen text and return a deterministic JSON-ready report.

    This is a heuristic screen over raw code points. It does not normalize the
    text and does not make network requests.
    """
    if not isinstance(text, str):
        raise TypeError("text must be a string")

    positions = _positions(text)
    findings: list[dict[str, object]] = []
    findings.extend(_scan_characters(text, positions))
    findings.extend(_scan_mixed_script(text, positions))
    findings.extend(_scan_punycode(text, positions, strict_punycode))
    findings.sort(key=lambda item: (
        int(item["offset"]), str(item["code"]), int(item["line"]), int(item["column"]),
        str(item["token"]), str(item["codepoint"]),
    ))

    counts = {code: 0 for code in CODES}
    for item in findings:
        counts[str(item["code"])] += 1

    return {
        "tool": TOOL_NAME,
        "version": __version__,
        "source": source,
        "summary": {
            "findings": len(findings),
            "suspicious": bool(findings),
            "characters": len(text),
            "lines": len(text.splitlines()),
            "by_code": counts,
        },
        "findings": findings,
    }


def validate_domain(domain: str) -> None:
    """Strictly validate a hostname; raise InputError on invalid data."""
    if not isinstance(domain, str) or not domain:
        raise InputError("invalid_domain", "domain must be a non-empty string")
    if any(ord(char) < 32 or ord(char) == 127 or char.isspace() for char in domain):
        raise InputError("invalid_domain", "domain contains whitespace or control characters")
    if any(unicodedata.category(char) == "Cf" for char in domain):
        raise InputError("invalid_domain", "domain contains an invisible format character")

    body = domain[:-1] if domain.endswith(".") else domain
    if not body:
        raise InputError("invalid_domain", "domain is empty")

    ascii_labels: list[str] = []
    for label in body.split("."):
        if not label:
            raise InputError("invalid_domain", "domain contains an empty label")
        try:
            encoded = label.encode("idna").decode("ascii")
        except UnicodeError as exc:
            raise InputError("invalid_domain", "domain label is not valid IDNA") from exc
        if (
            len(encoded) > 63
            or not _ASCII_LABEL.fullmatch(encoded)
            or encoded.startswith("-")
            or encoded.endswith("-")
        ):
            raise InputError("invalid_domain", "domain label must be 1-63 ASCII letters, digits, or internal hyphens")
        if encoded[:4].lower() == "xn--":
            try:
                decode_punycode_label(encoded)
            except (UnicodeError, ValueError) as exc:
                raise InputError("invalid_domain", "domain contains an invalid Punycode label") from exc
        ascii_labels.append(encoded.lower())

    if len(".".join(ascii_labels)) > 253:
        raise InputError("invalid_domain", "domain exceeds 253 ASCII characters")


def validate_url(url: str) -> None:
    """Strictly validate an http(s) URL without making any network request."""
    if not isinstance(url, str) or not url:
        raise InputError("invalid_url", "URL must be a non-empty string")
    if any(ord(char) < 32 or ord(char) == 127 or char.isspace() for char in url):
        raise InputError("invalid_url", "URL contains whitespace or control characters")

    try:
        parsed = urlsplit(url)
    except ValueError as exc:
        raise InputError("invalid_url", "URL could not be parsed") from exc
    if parsed.scheme.lower() not in {"http", "https"}:
        raise InputError("invalid_url", "URL scheme must be http or https")
    if not parsed.netloc or not parsed.hostname:
        raise InputError("invalid_url", "URL must include a hostname")
    try:
        _ = parsed.port
    except ValueError as exc:
        raise InputError("invalid_url", "URL contains an invalid port") from exc

    hostname = parsed.hostname
    if ":" in hostname:
        try:
            ipaddress.IPv6Address(hostname)
        except ValueError as exc:
            raise InputError("invalid_url", "URL contains an invalid IPv6 host") from exc
        return
    try:
        validate_domain(hostname)
    except InputError as exc:
        raise InputError("invalid_url", "URL hostname is invalid: " + exc.message) from exc


def audit_domain(domain: str) -> dict[str, object]:
    """Validate a hostname strictly, then screen its spelling."""
    validate_domain(domain)
    return scan_text(domain, source="domain", strict_punycode=True)


def audit_url(url: str) -> dict[str, object]:
    """Validate an http(s) URL, then screen its supplied text."""
    validate_url(url)
    return scan_text(url, source="url", strict_punycode=False)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=TOOL_NAME,
        description="Heuristically screen text for visually confusable or invisible characters. No network requests are made.",
    )
    parser.add_argument("text", nargs="?", help="inline text or URL to inspect; use '-' for stdin")
    parser.add_argument("--file", metavar="PATH", help="read UTF-8 text from PATH (or '-' for stdin)")
    parser.add_argument("--domain", metavar="NAME", help="strictly validate and inspect a hostname")
    parser.add_argument("--url", metavar="URL", help="strictly validate and inspect an http(s) URL")
    parser.add_argument("--json", action="store_true", help="emit JSON (the default and only output format)")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def _decode_utf8(data: bytes, label: str) -> str:
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise InputError("invalid_encoding", f"{label} is not valid UTF-8 at byte offset {exc.start}") from exc


def _read_file(path: str) -> str:
    try:
        data = Path(path).read_bytes()
    except OSError as exc:
        detail = exc.strerror or type(exc).__name__
        raise InputError("read_error", f"cannot read file: {detail}") from exc
    return _decode_utf8(data, "file")


def _read_stdin(stream: object) -> str:
    try:
        buffer = getattr(stream, "buffer", None)
        raw = buffer.read() if buffer is not None else stream.read()
    except OSError as exc:
        detail = exc.strerror or type(exc).__name__
        raise InputError("read_error", f"cannot read stdin: {detail}") from exc
    if isinstance(raw, bytes):
        return _decode_utf8(raw, "stdin")
    if not isinstance(raw, str):
        raise InputError("read_error", "stdin did not return text or bytes")
    return raw


def main(
    argv: list[str] | None = None,
    *,
    stdin: object = None,
    stdout: object = None,
    stderr: object = None,
) -> int:
    stdin = sys.stdin if stdin is None else stdin
    stdout = sys.stdout if stdout is None else stdout
    stderr = sys.stderr if stderr is None else stderr
    parser = _build_parser()
    args = parser.parse_args(argv)

    selected = [name for name in ("text", "file", "domain", "url") if getattr(args, name) is not None]
    if len(selected) > 1:
        parser.error("choose exactly one input: inline TEXT, --file PATH, --domain NAME, or --url URL")
    if not selected:
        parser.error("provide inline TEXT, --file PATH, --domain NAME, --url URL, or '-' for stdin")

    try:
        if args.domain is not None:
            report = audit_domain(args.domain)
        elif args.url is not None:
            report = audit_url(args.url)
        elif args.file is not None:
            if args.file == "-":
                report = scan_text(_read_stdin(stdin), source="stdin")
            else:
                report = scan_text(_read_file(args.file), source="file")
        elif args.text == "-":
            report = scan_text(_read_stdin(stdin), source="stdin")
        else:
            report = scan_text(args.text, source="text")
    except InputError as exc:
        error = {"error": {"code": exc.code, "message": exc.message}}
        stderr.write(json.dumps(error, ensure_ascii=True, sort_keys=True) + "\n")
        return 2

    stdout.write(json.dumps(report, ensure_ascii=True, sort_keys=True, indent=2) + "\n")
    return 1 if report["findings"] else 0


__all__ = [
    "BIDI_CONTROLS", "CODES", "CYRILLIC_HOMOGLYPHS", "GREEK_HOMOGLYPHS",
    "HOMOGLYPHS", "InputError", "TOOL_NAME", "ZERO_WIDTH", "__version__",
    "audit_domain", "audit_url", "decode_punycode_label", "main", "scan_text",
    "validate_domain", "validate_url",
]
