"""Offline, privacy-conscious RFC 5322 .eml metadata auditing."""
from __future__ import annotations

import json
import re
import string
from email import policy
from email.errors import MessageError
from email.header import decode_header
from email.message import Message
from email.parser import BytesParser
from email.utils import getaddresses
from typing import Any, Iterator

__version__ = "0.1.0"
MAX_HEADER_CHARS = 200
MAX_ATTACHMENT_BYTES = 20 * 1024 * 1024
REQUIRED_HEADERS = ("From", "To", "Subject", "Date")
_AUTH_STATUS_RE = re.compile(r"(?i)(?<![A-Za-z0-9_.-])(spf|dkim|dmarc)\s*=\s*([a-z]+)")
_AUTH_NAMES = ("spf", "dkim", "dmarc")
_B64_ALPHABET = frozenset(string.ascii_letters + string.digits + "+/")
_HEX_DIGITS = frozenset(string.hexdigits)


class EmailAuditError(ValueError):
    """Raised when input cannot be read as a UTF-8 RFC 5322 message."""


def _clip(text: str | None) -> str | None:
    if text is None:
        return None
    return text[:MAX_HEADER_CHARS]


def _decode_words_lenient(raw: str) -> str:
    """Fallback decoder for malformed encoded-words; never raises on bad charsets."""
    try:
        pieces = decode_header(raw)
    except (LookupError, ValueError, TypeError, UnicodeError):
        return raw
    output: list[str] = []
    for data, charset in pieces:
        if isinstance(data, bytes):
            try:
                output.append(data.decode(charset or "ascii", errors="replace"))
            except (LookupError, UnicodeError):
                output.append(data.decode("utf-8", errors="replace"))
        else:
            output.append(str(data))
    return "".join(output)


def _raw_header_values(message: Message, name: str) -> list[str]:
    wanted = name.casefold()
    try:
        return [str(value) for key, value in message.raw_items() if key.casefold() == wanted]
    except (AttributeError, TypeError, ValueError, LookupError, UnicodeError):
        return []


def _header_texts(message: Message, name: str) -> list[str]:
    """Return decoded, unfolded, nonempty header values in source order."""
    values = message.get_all(name, []) or []
    raw_values = _raw_header_values(message, name)
    texts: list[str] = []
    for index, value in enumerate(values):
        raw = raw_values[index] if index < len(raw_values) else ""
        try:
            decoded = str(value)
        except (UnicodeError, LookupError, ValueError, TypeError):
            decoded = _decode_words_lenient(raw)
        collapsed = " ".join(decoded.split())
        if collapsed:
            texts.append(collapsed)
    return texts


def _joined(texts: list[str]) -> str | None:
    return ", ".join(texts) if texts else None


def _parse_addresses(values: list[str]) -> list[str]:
    """Parse usable addr-specs, deduplicating case-insensitively in order."""
    try:
        parsed = getaddresses(values)
    except (ValueError, TypeError, IndexError):
        return []
    seen: set[str] = set()
    result: list[str] = []
    for _display, address in parsed:
        candidate = address.strip()
        if not candidate or candidate.count("@") != 1:
            continue
        local, _, domain = candidate.partition("@")
        if not local or not domain:
            continue
        key = candidate.casefold()
        if key not in seen:
            seen.add(key)
            result.append(candidate)
    return result


def _address_domain(address: str) -> str | None:
    if address.count("@") != 1:
        return None
    _local, separator, domain = address.rpartition("@")
    if not separator or not _local or not domain:
        return None
    normalized = domain.rstrip(".").casefold()
    return normalized or None


def _authentication_statuses(texts: list[str]) -> dict[str, str]:
    statuses = {name: "unknown" for name in _AUTH_NAMES}
    for text in texts:
        for match in _AUTH_STATUS_RE.finditer(text):
            name = match.group(1).lower()
            status = match.group(2).lower()
            if name in statuses:
                statuses[name] = status
    return statuses


def _iter_parts(message: Message) -> Iterator[Message]:
    """Walk MIME containers but never descend into embedded message/rfc822."""
    yield message
    if message.get_content_type() == "message/rfc822":
        return
    if message.get_content_maintype() == "multipart":
        payload = message.get_payload()
        if isinstance(payload, list):
            for child in payload:
                if isinstance(child, Message):
                    yield from _iter_parts(child)


def _attachment_filename(part: Message) -> str | None:
    try:
        value = part.get_filename()
    except (UnicodeError, LookupError, ValueError, TypeError, AttributeError):
        return None
    if value is None:
        return None
    try:
        text = str(value)
    except (UnicodeError, LookupError, ValueError, TypeError):
        return None
    cleaned = " ".join(text.split())
    return cleaned or None


def _content_type(part: Message) -> str:
    try:
        return part.get_content_type().lower()
    except (ValueError, TypeError, AttributeError):
        return "application/octet-stream"


def _content_disposition(part: Message) -> str | None:
    try:
        return part.get_content_disposition()
    except (ValueError, TypeError, AttributeError):
        return None


def _transfer_encoding(part: Message) -> str:
    try:
        value = part.get("Content-Transfer-Encoding")
    except (UnicodeError, LookupError, ValueError, TypeError):
        return "7bit"
    if value is None:
        return "7bit"
    match = re.match(r"[a-z0-9-]+", str(value).strip().lower())
    return match.group(0) if match else "7bit"


def _base64_decoded_size(text: str) -> int:
    """Decoded byte length from base64 text without allocating decoded data."""
    count = sum(1 for char in text if char in _B64_ALPHABET)
    return (count * 3) // 4


def _quoted_printable_decoded_size(text: str) -> int:
    """Decoded byte length for quoted-printable text without materializing it."""
    size = 0
    index = 0
    length = len(text)
    while index < length:
        char = text[index]
        if char == "=":
            if index + 2 < length and text[index + 1] in _HEX_DIGITS and text[index + 2] in _HEX_DIGITS:
                size += 1
                index += 3
                continue
            if index + 1 < length and text[index + 1] == "\n":
                index += 2
                continue
            if index + 2 < length and text[index + 1] == "\r" and text[index + 2] == "\n":
                index += 3
                continue
        size += 1
        index += 1
    return size


def _serialize_embedded_message(item: Message) -> bytes:
    try:
        return item.as_bytes(policy=policy.default)
    except (UnicodeError, LookupError, ValueError, TypeError):
        try:
            return str(item).encode("utf-8", errors="surrogateescape")
        except (UnicodeError, ValueError):
            return b""


def _payload_bytes(part: Message) -> int:
    """Return decoded payload byte size without decoding or retaining content."""
    raw = part.get_payload(decode=False)
    if isinstance(raw, list):
        return sum(len(_serialize_embedded_message(item)) for item in raw if isinstance(item, Message))
    if raw is None:
        return 0
    encoding = _transfer_encoding(part)
    if isinstance(raw, bytes):
        if encoding == "base64":
            return _base64_decoded_size(raw.decode("ascii", errors="ignore"))
        if encoding == "quoted-printable":
            return _quoted_printable_decoded_size(raw.decode("latin-1"))
        return len(raw)
    text = str(raw)
    if encoding == "base64":
        return _base64_decoded_size(text)
    if encoding == "quoted-printable":
        return _quoted_printable_decoded_size(text)
    return len(text.encode("utf-8", errors="surrogateescape"))


def audit_bytes(
    raw: bytes | bytearray | memoryview,
    *,
    max_attachment_bytes: int = MAX_ATTACHMENT_BYTES,
) -> dict[str, Any]:
    """Audit one UTF-8 RFC 5322 message; never executes or writes content."""
    if not isinstance(raw, (bytes, bytearray, memoryview)):
        raise TypeError("raw message must be bytes-like")
    if type(max_attachment_bytes) is not int or max_attachment_bytes < 1:
        raise ValueError("max_attachment_bytes must be a positive integer")
    data = bytes(raw)
    if data.startswith(b"\xef\xbb\xbf"):
        data = data[3:]
    if not data.strip():
        raise EmailAuditError("email input is empty")
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        raise EmailAuditError("input is not valid UTF-8") from None
    try:
        message = BytesParser(policy=policy.default).parsebytes(data)
    except (MessageError, ValueError, LookupError, UnicodeError, TypeError, IndexError):
        raise EmailAuditError("input could not be parsed as an email message") from None
    if not message.keys():
        raise EmailAuditError("input is not an RFC 5322 message: no header fields found")

    header_names = ("From", "To", "Subject", "Date", "Message-ID", "Reply-To", "Return-Path", "Authentication-Results")
    texts = {name: _header_texts(message, name) for name in header_names}
    headers = {
        "from": _clip(_joined(texts["From"])),
        "to": _clip(_joined(texts["To"])),
        "subject": _clip(_joined(texts["Subject"])),
        "date": _clip(_joined(texts["Date"])),
        "message_id": _clip(_joined(texts["Message-ID"])),
    }

    findings: list[dict[str, str]] = []
    for header_name in REQUIRED_HEADERS:
        if not texts[header_name]:
            findings.append({
                "code": "missing_header",
                "severity": "warning",
                "field": header_name,
                "detail": f"Required header '{header_name}' is missing or empty.",
            })

    from_addresses = _parse_addresses(texts["From"])
    if texts["From"] and not from_addresses:
        findings.append({
            "code": "invalid_from_header",
            "severity": "warning",
            "detail": "From header does not contain a usable email address.",
        })
    if len(from_addresses) > 1:
        findings.append({
            "code": "multiple_from_addresses",
            "severity": "warning",
            "detail": f"From header contains {len(from_addresses)} distinct addresses.",
        })

    from_domains = {domain for address in from_addresses if (domain := _address_domain(address))}
    if from_domains:
        for header_name in ("Reply-To", "Return-Path"):
            if not texts[header_name]:
                continue
            mismatched = sorted({
                domain
                for address in _parse_addresses(texts[header_name])
                if (domain := _address_domain(address)) and domain not in from_domains
            })
            if mismatched:
                findings.append({
                    "code": "domain_mismatch",
                    "severity": "warning",
                    "field": header_name,
                    "detail": (
                        f"{header_name} domain {', '.join(mismatched)} does not match "
                        f"From domain(s): {', '.join(sorted(from_domains))}."
                    ),
                })

    attachments: list[dict[str, Any]] = []
    for part in _iter_parts(message):
        if part.get_content_maintype() == "multipart":
            continue
        filename = _attachment_filename(part)
        disposition = _content_disposition(part)
        if disposition != "attachment" and filename is None:
            continue
        size = _payload_bytes(part)
        oversized = size > max_attachment_bytes
        attachments.append({
            "filename": filename,
            "content_type": _content_type(part),
            "bytes": size,
            "oversized": oversized,
        })
        if oversized:
            label = filename if filename is not None else f"attachment {len(attachments)}"
            findings.append({
                "code": "attachment_too_large",
                "severity": "warning",
                "detail": (
                    f"{label}: payload is {size} bytes, above the {max_attachment_bytes}-byte limit; "
                    "payload was not decoded."
                ),
            })

    warnings = sum(1 for item in findings if item["severity"] == "warning")
    errors = sum(1 for item in findings if item["severity"] == "error")
    return {
        "headers": headers,
        "attachments": attachments,
        "authentication_results": _authentication_statuses(texts["Authentication-Results"]),
        "findings": findings,
        "summary": {
            "findings": len(findings),
            "warnings": warnings,
            "errors": errors,
            "attachments": len(attachments),
            "oversized_attachments": sum(1 for item in attachments if item["oversized"]),
        },
    }


def render_report(report: dict[str, Any]) -> str:
    """Serialize a stable, UTF-8, newline-terminated JSON report."""
    return json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n"


__all__ = [
    "EmailAuditError",
    "MAX_ATTACHMENT_BYTES",
    "MAX_HEADER_CHARS",
    "REQUIRED_HEADERS",
    "__version__",
    "audit_bytes",
    "render_report",
]
