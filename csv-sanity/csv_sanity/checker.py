"""Read-only CSV structure inspection."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any


class CsvFormatError(Exception):
    """Raised when the input is not parseable as strict CSV."""


def analyze_csv(path: str | Path, delimiter: str = ",") -> dict[str, Any]:
    """Analyze a UTF-8 CSV file without modifying it."""
    if len(delimiter) != 1 or delimiter in {"\r", "\n", "\0"}:
        raise ValueError("delimiter must be one character other than CR, LF, or NUL")

    source = Path(path)
    header: list[str] | None = None
    data_rows = 0
    mismatched_rows: list[dict[str, int]] = []

    with source.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, delimiter=delimiter, strict=True)
        while True:
            record_start = reader.line_num + 1
            try:
                row = next(reader)
            except StopIteration:
                break
            except csv.Error as exc:
                error_line = max(reader.line_num, record_start)
                raise CsvFormatError(
                    f"invalid CSV syntax at physical line {error_line}: {exc}"
                ) from exc

            record_end = reader.line_num
            if not row:
                continue

            if header is None:
                header = row
                continue

            data_rows += 1
            if len(row) != len(header):
                mismatched_rows.append(
                    {
                        "physical_line": record_start,
                        "physical_line_end": record_end,
                        "expected_fields": len(header),
                        "actual_fields": len(row),
                    }
                )

    if header is None:
        header = []

    empty_header_columns = [
        column for column, name in enumerate(header, start=1) if name == ""
    ]
    positions: dict[str, list[int]] = {}
    for column, name in enumerate(header, start=1):
        positions.setdefault(name, []).append(column)
    duplicate_headers = [
        {"name": name, "columns": columns}
        for name, columns in positions.items()
        if len(columns) > 1
    ]

    issues_found = bool(empty_header_columns or duplicate_headers or mismatched_rows)
    return {
        "file": str(source),
        "delimiter": delimiter,
        "has_header": bool(header),
        "data_rows": data_rows,
        "field_count": len(header),
        "empty_header_columns": empty_header_columns,
        "duplicate_headers": duplicate_headers,
        "mismatched_rows": mismatched_rows,
        "issues_found": issues_found,
    }
