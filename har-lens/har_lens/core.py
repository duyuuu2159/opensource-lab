"""Offline, privacy-preserving performance summaries for HAR 1.2 captures."""
from __future__ import annotations

from collections import Counter
import json
import math
from pathlib import Path
from typing import Any
from urllib.parse import unquote_plus, urlsplit

__all__ = [
    "HarLensError",
    "analyze_har",
    "parse_har",
    "percentile",
    "render_report",
    "sanitize_url",
]

STATUS_CATEGORIES = (
    "success",
    "redirect",
    "client_error",
    "server_error",
    "informational",
    "other",
)


class HarLensError(ValueError):
    """Invalid input; messages are designed not to echo captured field values."""


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise HarLensError("invalid HAR JSON: duplicate object key")
        result[key] = value
    return result


def _reject_constant(value: str) -> None:
    raise HarLensError("invalid HAR JSON: non-finite numbers are not allowed")


def parse_har(data: str | bytes | bytearray) -> dict[str, Any]:
    """Decode UTF-8 JSON without accepting duplicate keys or NaN/Infinity."""
    if isinstance(data, (bytes, bytearray)):
        try:
            text = bytes(data).decode("utf-8-sig")
        except UnicodeDecodeError:
            raise HarLensError("input is not valid UTF-8") from None
    elif isinstance(data, str):
        text = data[1:] if data.startswith("\ufeff") else data
    else:
        raise HarLensError("HAR input must be UTF-8 text or bytes")
    try:
        document = json.loads(
            text,
            object_pairs_hook=_unique_object,
            parse_constant=_reject_constant,
        )
    except HarLensError:
        raise
    except json.JSONDecodeError as exc:
        raise HarLensError(
            f"invalid JSON at line {exc.lineno}, column {exc.colno}"
        ) from None
    except (ValueError, RecursionError):
        raise HarLensError("invalid or excessively nested JSON document") from None
    if not isinstance(document, dict):
        raise HarLensError("HAR root must be a JSON object")
    return document


def _is_real_number(value: object) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def _host_for_output(hostname: str) -> str:
    return f"[{hostname}]" if ":" in hostname else hostname


def sanitize_url(raw_url: str, include_query_names: bool = False) -> tuple[str, str]:
    """Return a safe absolute URL and its host; drop credentials and port.

    The output is scheme://host/path, optionally followed by a sorted list of
    query *names* joined by '&'. Query values and fragments are never emitted.
    """
    if not isinstance(raw_url, str) or not raw_url:
        raise HarLensError("entry URL must be a non-empty string")
    try:
        parts = urlsplit(raw_url)
        scheme = parts.scheme.lower()
        hostname = parts.hostname
        path = parts.path or "/"
    except ValueError:
        raise HarLensError("entry URL is malformed") from None
    if not scheme or not hostname:
        raise HarLensError("entry URL must be absolute and include a host")
    host = _host_for_output(hostname)
    safe = f"{scheme}://{host}{path}"
    if include_query_names and parts.query:
        # Explicit "name=value" pairs only: a bare "?sometoken" is treated as
        # an opaque value and omitted, never relabelled as a query name.
        names = []
        for pair in parts.query.split("&"):
            if "=" not in pair:
                continue
            raw_name, _raw_value = pair.split("=", 1)
            name = unquote_plus(raw_name)
            if name:
                names.append(name)
        names.sort()
        if names:
            safe += "?" + "&".join(names)
    return safe, host


def _percentile(values: list[float], fraction: float) -> float | None:
    if not values:
        return None
    if (
        not _is_real_number(fraction)
        or not 0.0 <= float(fraction) <= 1.0
    ):
        raise ValueError("percentile fraction must be between 0 and 1")
    ordered = sorted(values)
    position = (len(ordered) - 1) * float(fraction)
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return float(ordered[lower])
    weight = position - lower
    return float(ordered[lower] + (ordered[upper] - ordered[lower]) * weight)


def percentile(values: list[float], fraction: float) -> float | None:
    """Linear-interpolated percentile (Hyndman-Fan type 7, like numpy)."""
    return _percentile(values, fraction)


def _status_category(status: int) -> str:
    if 100 <= status <= 199:
        return "informational"
    if 200 <= status <= 299:
        return "success"
    if 300 <= status <= 399:
        return "redirect"
    if 400 <= status <= 499:
        return "client_error"
    if 500 <= status <= 599:
        return "server_error"
    return "other"


def _read_transfer_size(response: dict[str, Any], index: int) -> int:
    if "_transferSize" in response and response["_transferSize"] is not None:
        value = response["_transferSize"]
    else:
        if "bodySize" not in response:
            raise HarLensError(
                f"entry {index}: response requires _transferSize or bodySize"
            )
        value = response["bodySize"]
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise HarLensError(
            f"entry {index}: transfer size must be a non-negative integer"
        )
    return value


def analyze_har(
    document: object,
    top: int = 10,
    include_query_names: bool = False,
) -> dict[str, Any]:
    """Validate a HAR 1.2-shaped document and return a minimal, safe report.

    Only the fields required for timing and aggregate statistics are read.
    Headers, cookies, post data, content, and raw URLs never enter the report.
    """
    if isinstance(top, bool) or not isinstance(top, int) or top < 0:
        raise HarLensError("top must be a non-negative integer")
    if not isinstance(document, dict):
        raise HarLensError("HAR root must be a JSON object")
    log = document.get("log")
    if not isinstance(log, dict):
        raise HarLensError("HAR log must be an object")
    version = log.get("version")
    if not isinstance(version, str):
        raise HarLensError("log.version must be a string")
    if version != "1.2":
        raise HarLensError("unsupported HAR version; expected 1.2")
    pages = log.get("pages")
    if not isinstance(pages, list):
        raise HarLensError("log.pages must be an array")
    for page_index, page in enumerate(pages):
        if not isinstance(page, dict):
            raise HarLensError(f"log.pages[{page_index}] must be an object")
    entries = log.get("entries")
    if not isinstance(entries, list):
        raise HarLensError("log.entries must be an array")

    method_counts: Counter[str] = Counter()
    host_counts: Counter[str] = Counter()
    status_counts: Counter[str] = Counter()
    durations: list[float] = []
    total_transfer = 0
    failed = 0
    slowest: list[dict[str, Any]] = []

    for index, entry in enumerate(entries):
        if not isinstance(entry, dict):
            raise HarLensError(f"entry {index}: must be an object")
        raw_duration = entry.get("time")
        if not _is_real_number(raw_duration) or raw_duration < 0:
            raise HarLensError(
                f"entry {index}: time must be a finite non-negative number"
            )
        duration = float(raw_duration)

        request = entry.get("request")
        if not isinstance(request, dict):
            raise HarLensError(f"entry {index}: request must be an object")
        raw_method = request.get("method")
        if not isinstance(raw_method, str) or not raw_method.strip():
            raise HarLensError(f"entry {index}: request.method must be a string")
        method = raw_method.strip().upper()
        raw_url = request.get("url")
        if not isinstance(raw_url, str):
            raise HarLensError(f"entry {index}: request.url must be a string")
        try:
            safe_url, host = sanitize_url(raw_url, include_query_names)
        except HarLensError as exc:
            raise HarLensError(f"entry {index}: {exc}") from None

        response = entry.get("response")
        if not isinstance(response, dict):
            raise HarLensError(f"entry {index}: response must be an object")
        status = response.get("status")
        if isinstance(status, bool) or not isinstance(status, int):
            raise HarLensError(f"entry {index}: response.status must be an integer")
        if status != 0 and not 100 <= status <= 599:
            raise HarLensError(
                f"entry {index}: response.status must be 0 or an HTTP status code"
            )
        transfer_size = _read_transfer_size(response, index)

        category = _status_category(status)
        method_counts[method] += 1
        host_counts[host] += 1
        if category != "other":
            status_counts[category] += 1
        durations.append(duration)
        total_transfer += transfer_size
        is_failed = status == 0 or status >= 400
        if is_failed:
            failed += 1
        slowest.append(
            {
                "entry_index": index,
                "duration_ms": duration,
                "method": method,
                "status": status,
                "transfer_size_bytes": transfer_size,
                "host": host,
                "url": safe_url,
            }
        )

    slowest.sort(key=lambda item: (-item["duration_ms"], item["entry_index"]))
    summary = {
        "entries": len(entries),
        "methods": dict(sorted(method_counts.items())),
        "status_categories": {
            category: status_counts.get(category, 0)
            for category in STATUS_CATEGORIES
        },
        "hosts": dict(sorted(host_counts.items())),
        "duration_ms": {
            "p50": _percentile(durations, 0.50),
            "p95": _percentile(durations, 0.95),
        },
        "transfer_size_bytes": total_transfer,
        "failed_status_count": failed,
    }
    return {"summary": summary, "top_requests": slowest[:top]}


def render_report(report: dict[str, Any]) -> str:
    """Render deterministic UTF-8 JSON text, rejecting non-finite numbers."""
    return json.dumps(
        report,
        ensure_ascii=False,
        sort_keys=True,
        indent=2,
        allow_nan=False,
    ) + "\n"
