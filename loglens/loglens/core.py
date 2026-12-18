"""Core JSON Lines parsing and aggregation."""

from collections import Counter
import json
from typing import Iterable


def _reject_constant(value: str) -> None:
    raise ValueError(f"invalid JSON constant: {value}")


def normalize_level(value: str) -> str:
    """Normalize a level value for counting and filtering."""
    return value.casefold()


def summarize_lines(lines: Iterable[str], level: str | None = None) -> dict[str, object]:
    """Summarize JSON Lines input, optionally selecting one normalized level.

    ``total`` counts valid JSON values matching the filter. Invalid JSON lines
    are counted separately and remain included regardless of the filter.
    Any valid JSON value without a string ``level`` field is counted as
    ``unknown``.
    """
    selected_level = normalize_level(level) if level is not None else None
    counts: Counter[str] = Counter()
    invalid_json = 0

    for line in lines:
        try:
            record = json.loads(line, parse_constant=_reject_constant)
        except (json.JSONDecodeError, ValueError):
            invalid_json += 1
            continue

        raw_level = record.get("level") if isinstance(record, dict) else None
        record_level = normalize_level(raw_level) if isinstance(raw_level, str) else "unknown"
        if selected_level is not None and record_level != selected_level:
            continue
        counts[record_level] += 1

    return {
        "total": sum(counts.values()),
        "levels": dict(sorted(counts.items())),
        "invalid_json": invalid_json,
    }