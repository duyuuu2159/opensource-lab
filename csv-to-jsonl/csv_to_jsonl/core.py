"""Validated CSV to JSON Lines conversion."""
from __future__ import annotations

import csv
import io
import json
from collections import defaultdict


class CsvToJsonlError(ValueError):
    """Raised when CSV structure is invalid."""


def _validate_delimiter(delimiter: str) -> None:
    if len(delimiter) != 1 or delimiter in {"\r", "\n", "\0", '"'}:
        raise CsvToJsonlError("delimiter must be one character other than CR, LF, NUL, or double quote")


def convert_text(text: str, delimiter: str = ",") -> str:
    """Validate all CSV rows, then return newline-terminated JSONL text.

    Empty physical rows are skipped. Field names are preserved exactly and in
    source order; empty/whitespace-only and duplicate names are rejected.
    """
    _validate_delimiter(delimiter)
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter, strict=True)
    header: list[str] | None = None
    json_lines: list[str] = []

    while True:
        row_start = reader.line_num + 1
        try:
            row = next(reader)
        except StopIteration:
            break
        except csv.Error as exc:
            line = max(reader.line_num, row_start)
            raise CsvToJsonlError(f"line {line}: invalid CSV syntax: {exc}") from exc

        if not row:
            continue
        if header is None:
            header = row
            empty_columns = [index for index, name in enumerate(header, 1) if not name.strip()]
            occurrences: dict[str, list[int]] = defaultdict(list)
            for index, name in enumerate(header, 1):
                occurrences[name].append(index)
            duplicate_headers = {name: columns for name, columns in occurrences.items() if len(columns) > 1}
            issues: list[str] = []
            if empty_columns:
                issues.append("empty header column(s) " + ", ".join(map(str, empty_columns)))
            if duplicate_headers:
                duplicates = ", ".join(f"{name!r} (columns {', '.join(map(str, columns))})" for name, columns in sorted(duplicate_headers.items()))
                issues.append("duplicate header(s) " + duplicates)
            if issues:
                raise CsvToJsonlError(f"line {row_start}: " + "; ".join(issues))
            continue

        if len(row) != len(header):
            line_end = reader.line_num
            if line_end != row_start:
                location = f"lines {row_start}-{line_end}"
            else:
                location = f"line {row_start}"
            raise CsvToJsonlError(f"{location}: expected {len(header)} field(s), got {len(row)}")
        record = dict(zip(header, row))
        json_lines.append(json.dumps(record, ensure_ascii=False, separators=(",", ":")))

    if header is None:
        raise CsvToJsonlError(f"line {max(reader.line_num + 1, 1)}: missing CSV header")
    return "\n".join(json_lines) + ("\n" if json_lines else "")
