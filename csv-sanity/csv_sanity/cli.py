"""Command-line interface for csv-sanity."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence

from .checker import CsvFormatError, analyze_csv


def _one_character(value: str) -> str:
    if len(value) != 1 or value in {"\r", "\n", "\0"}:
        raise argparse.ArgumentTypeError("delimiter must be one character other than CR, LF, or NUL")
    return value


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="csv-sanity",
        description="Check CSV headers and row field counts; emit a JSON report.",
    )
    parser.add_argument("file", help="UTF-8 or UTF-8-BOM CSV file to inspect")
    parser.add_argument(
        "--delimiter",
        type=_one_character,
        default=",",
        help="single-character field delimiter (default: comma)",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        report = analyze_csv(args.file, delimiter=args.delimiter)
    except UnicodeDecodeError as exc:
        print(
            f"csv-sanity: {args.file}: invalid UTF-8 at byte offset "
            f"{exc.start}: {exc.reason}",
            file=sys.stderr,
        )
        return 2
    except (OSError, CsvFormatError, ValueError) as exc:
        print(f"csv-sanity: {args.file}: {exc}", file=sys.stderr)
        return 2

    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 1 if report["issues_found"] else 0
