"""Command-line entry point for pathlint."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Optional, Sequence

from .core import ScanError, scan

PROGRAM_NAME = "pathlint"


def _non_negative_int(value: str) -> int:
    if not (value.isascii() and value.isdigit()):
        raise argparse.ArgumentTypeError(
            f"invalid depth {value!r}; expected a non-negative integer"
        )
    return int(value, 10)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=PROGRAM_NAME,
        description="Read-only scan for portable relative path names.",
    )
    parser.add_argument(
        "directory",
        nargs="?",
        default=".",
        help="directory to scan without following links (default: current directory)",
    )
    parser.add_argument(
        "--max-depth",
        metavar="N",
        type=_non_negative_int,
        default=None,
        help="scan entries at depth 1..N below the root; 0 scans nothing (default: unlimited)",
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Run pathlint; return 0 when clean, 1 on findings, 2 on errors."""
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        report = scan(args.directory, max_depth=args.max_depth)
    except (ScanError, ValueError, OSError) as exc:
        print(f"{PROGRAM_NAME}: error: {exc}", file=sys.stderr)
        return 2

    # ensure_ascii keeps output byte-stable on any stdout encoding.
    json.dump(report.to_dict(), sys.stdout, indent=2, ensure_ascii=True)
    sys.stdout.write("\n")
    return 1 if report.findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
