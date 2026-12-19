"""Offline URL canonicalization and privacy cleanup.

This module contains the complete normalization policy.  It uses only the
Python standard library and never performs network or filesystem access.
"""

from __future__ import annotations

import ipaddress
import json
import re
from typing import Any, Iterable, Mapping
from urllib.parse import unquote_plus

__all__ = [
    "DEFAULT_PORTS",
    "DEFAULT_TRACKING_PARAMS",
    "RESULT_FIELDS",
    "InvalidURLError",
    "canonicalize_url",
    "normalize_url",
    "normalize_urls",
    "result_to_json",
]

# Explicit default ports.  Schemes outside this mapping keep any given port.
DEFAULT_PORTS = {"http": 80, "https": 443}

# Exact key names that are removed unless keep_tracking=True.  The utm_*
# family is handled separately as a prefix and is intentionally not listed.
DEFAULT_TRACKING_PARAMS = frozenset({"fbclid", "gclid", "mc_eid", "mc_cid", "ref"})
TRACKING_PREFIX = "utm_"

RESULT_FIELDS = (
    "input_index",
    "normalized_url",
    "removed_params",
    "had_credentials",
    "had_fragment",
    "changed",
    "query_count",
)

_SCHEME_RE = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*:")
_FORBIDDEN_CHARS = frozenset('<>"{}|\\^`')
_HEX_DIGITS = frozenset("0123456789abcdefABCDEF")
_REG_NAME_EXTRA = frozenset("-._~!$&'()*+,;=")


class InvalidURLError(ValueError):
    """Raised when an input is not an accepted absolute URL.

    Messages describe the reason without echoing the URL, so credentials and
    query values are not copied into diagnostics.
    """


def _validate_percent_encoding(value: str, component: str) -> None:
    """Reject a stray or truncated percent escape in one URL component."""
    position = 0
    while True:
        position = value.find("%", position)
        if position == -1:
            return
        if (
            position + 2 >= len(value)
            or value[position + 1] not in _HEX_DIGITS
            or value[position + 2] not in _HEX_DIGITS
        ):
            raise InvalidURLError(f"malformed percent-encoding in {component}")
        position += 3


def _normalize_reg_name(raw_host: str) -> str:
    """Validate and lowercase a registered name (everything except IPv6)."""
    if not raw_host:
        raise InvalidURLError("missing host")
    for character in raw_host:
        if character == "%":
            raise InvalidURLError("percent-encoding is not accepted in host")
        if not (character.isalnum() or character in _REG_NAME_EXTRA):
            raise InvalidURLError("invalid character in host")
    # lower() is a lexical, locale-independent lowercase operation.  No IDNA
    # mapping, trailing-dot removal, or DNS lookup is performed.
    return raw_host.lower()


def _normalize_ipv6(literal: str) -> str:
    """Validate a bracketed IPv6 literal and return it with brackets."""
    address, separator, zone = literal.partition("%")
    try:
        ipaddress.IPv6Address(address)
    except ValueError:
        raise InvalidURLError("invalid IPv6 host literal") from None
    if separator and (not zone.startswith("25") or len(zone) == 2 or "%" in zone or "[" in zone or "]" in zone):
        raise InvalidURLError("invalid IPv6 zone identifier")
    # Hosts are lowercased as text; the textual compression is left untouched.
    return "[" + literal.lower() + "]"


def _parse_port(raw_port: str) -> int | None:
    """Return an integer port, or None for an empty port suffix."""
    if raw_port == "":
        return None
    if not all("0" <= character <= "9" for character in raw_port):
        raise InvalidURLError("port must contain only ASCII digits")
    significant = raw_port.lstrip("0")
    if significant == "":
        return 0
    if len(significant) > 5:
        raise InvalidURLError("port is outside the range 0-65535")
    value = int(significant)
    if value > 65535:
        raise InvalidURLError("port is outside the range 0-65535")
    return value


def _split_authority(authority: str) -> tuple[str, str, int | None, bool]:
    """Return (raw_userinfo, lowercase_host, numeric_port, had_userinfo)."""
    at_sign = authority.rfind("@")
    if at_sign == -1:
        userinfo = ""
        hostport = authority
        had_credentials = False
    else:
        userinfo = authority[:at_sign]
        hostport = authority[at_sign + 1 :]
        had_credentials = True
        _validate_percent_encoding(userinfo, "userinfo")

    if not hostport:
        raise InvalidURLError("missing host")

    if hostport.startswith("["):
        closing = hostport.find("]")
        if closing == -1:
            raise InvalidURLError("unclosed IPv6 host bracket")
        host = _normalize_ipv6(hostport[1:closing])
        remainder = hostport[closing + 1 :]
        if remainder == "":
            raw_port = None
        elif remainder.startswith(":"):
            raw_port = remainder[1:]
        else:
            raise InvalidURLError("unexpected characters after IPv6 host literal")
    else:
        if "[" in hostport or "]" in hostport:
            raise InvalidURLError("unexpected bracket in host")
        if hostport.count(":") > 1:
            raise InvalidURLError("IPv6 host literals must be enclosed in brackets")
        if ":" in hostport:
            raw_host, raw_port = hostport.split(":", 1)
        else:
            raw_host, raw_port = hostport, None
        host = _normalize_reg_name(raw_host)

    port = None if raw_port is None else _parse_port(raw_port)
    return userinfo, host, port, had_credentials


def _prepare_names(values: Iterable[str], option: str) -> set[str]:
    """Materialize a strip/keep option, rejecting empty or non-string names."""
    if isinstance(values, str):
        values = (values,)
    try:
        iterator = iter(values)
    except TypeError:
        raise ValueError(f"{option} must be an iterable of parameter names") from None
    names: set[str] = set()
    for value in iterator:
        if not isinstance(value, str) or value == "":
            raise ValueError(f"{option} parameter names must be non-empty strings")
        names.add(value)
    return names


def _is_removed(
    key: str,
    *,
    keep_tracking: bool,
    strip_names: set[str],
    keep_names: set[str],
) -> bool:
    """Apply policy precedence: keep > explicit strip > default tracking."""
    if key in keep_names:
        return False
    if key in strip_names:
        return True
    if not keep_tracking and (key.startswith(TRACKING_PREFIX) or key in DEFAULT_TRACKING_PARAMS):
        return True
    return False


def normalize_url(
    url: str,
    *,
    keep_userinfo: bool = False,
    keep_tracking: bool = False,
    strip: Iterable[str] = (),
    keep: Iterable[str] = (),
    input_index: int = 0,
) -> dict[str, Any]:
    """Normalize one absolute URL and return its privacy report.

    The input must have the form ``scheme://authority[path][?query][#fragment]``.
    ``strip`` adds exact parameter names to the removal set; ``keep`` wins
    over both the defaults and ``strip``.  Names are compared with decoded,
    case-sensitive query keys.  InvalidURLError is raised for invalid input;
    a partial result is never returned.
    """
    if not isinstance(url, str):
        raise InvalidURLError("URL must be a string")
    if not url:
        raise InvalidURLError("URL is empty")

    strip_names = _prepare_names(strip, "strip")
    keep_names = _prepare_names(keep, "keep")

    for character in url:
        if (
            ord(character) <= 0x20
            or ord(character) == 0x7F
            or character.isspace()
            or character in _FORBIDDEN_CHARS
        ):
            raise InvalidURLError("URL contains whitespace, a control character, or a forbidden character")

    before_fragment, fragment_marker, fragment = url.partition("#")
    had_fragment = fragment_marker == "#"
    _validate_percent_encoding(fragment, "fragment")

    before_query, _query_marker, raw_query = before_fragment.partition("?")
    _validate_percent_encoding(raw_query, "query")

    scheme_match = _SCHEME_RE.match(before_query)
    if scheme_match is None:
        raise InvalidURLError("missing or invalid scheme")
    scheme = scheme_match.group(0)[:-1].lower()
    remainder = before_query[scheme_match.end() :]
    if not remainder.startswith("//"):
        raise InvalidURLError("expected an absolute URL of the form scheme://host/...")

    hierarchy = remainder[2:]
    slash = hierarchy.find("/")
    if slash == -1:
        authority = hierarchy
        path = ""
    else:
        authority = hierarchy[:slash]
        path = hierarchy[slash:]
    if not authority:
        raise InvalidURLError("missing host")

    raw_userinfo, host, port, had_credentials = _split_authority(authority)
    _validate_percent_encoding(path, "path")

    if DEFAULT_PORTS.get(scheme) == port:
        port = None

    removed_params: list[str] = []
    kept: list[tuple[str, str]] = []
    if raw_query:
        for raw_part in raw_query.split("&"):
            if raw_part == "":
                # Empty fields add no key or value to the canonical query.
                continue
            raw_key = raw_part.split("=", 1)[0]
            # Decoding is used only to classify and sort a key.  The raw
            # spelling (including %HH case and '+') is emitted untouched.
            decoded_key = unquote_plus(raw_key, encoding="utf-8", errors="replace")
            if _is_removed(
                decoded_key,
                keep_tracking=keep_tracking,
                strip_names=strip_names,
                keep_names=keep_names,
            ):
                removed_params.append(decoded_key)
            else:
                kept.append((decoded_key, raw_part))
    # Python's sort is stable, so parameters with equal keys keep input order.
    kept.sort(key=lambda item: item[0])

    pieces = [scheme, "://"]
    if keep_userinfo and had_credentials:
        pieces.extend((raw_userinfo, "@"))
    pieces.append(host)
    if port is not None:
        pieces.extend((":", str(port)))
    pieces.append(path if path else "/")
    if kept:
        pieces.extend(("?", "&".join(raw_part for _key, raw_part in kept)))
    normalized_url = "".join(pieces)

    return {
        "input_index": input_index,
        "normalized_url": normalized_url,
        "removed_params": removed_params,
        "had_credentials": had_credentials,
        "had_fragment": had_fragment,
        "changed": normalized_url != url,
        "query_count": len(kept),
    }


def normalize_urls(
    urls: Iterable[str],
    *,
    keep_userinfo: bool = False,
    keep_tracking: bool = False,
    strip: Iterable[str] = (),
    keep: Iterable[str] = (),
) -> list[dict[str, Any]]:
    """Normalize an iterable in order, assigning zero-based input indexes.

    All-or-nothing: the first invalid URL raises InvalidURLError and no list
    is returned.
    """
    strip_names = tuple(_prepare_names(strip, "strip"))
    keep_names = tuple(_prepare_names(keep, "keep"))
    results: list[dict[str, Any]] = []
    for input_index, url in enumerate(urls):
        results.append(
            normalize_url(
                url,
                keep_userinfo=keep_userinfo,
                keep_tracking=keep_tracking,
                strip=strip_names,
                keep=keep_names,
                input_index=input_index,
            )
        )
    return results


# Readable alias for callers coming from canonicalization terminology.
canonicalize_url = normalize_url


def result_to_json(result: Mapping[str, Any]) -> str:
    """Serialize a result as compact, ASCII-safe JSON in the fixed field order."""
    try:
        ordered = {field: result[field] for field in RESULT_FIELDS}
    except (KeyError, TypeError):
        raise ValueError("result does not contain the required urlcanon fields") from None
    return json.dumps(ordered, ensure_ascii=True, separators=(",", ":"), allow_nan=False)
