"""Command-line entry point for archive-audit."""
from __future__ import annotations

import argparse
import sys

from .core import ArchiveAuditError, audit_archive, report_json


def _positive_float(value: str) -> float:
    try:
        parsed = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("max-ratio must be a positive finite number") from exc
    if parsed <= 0 or parsed == float("inf") or parsed != parsed:
        raise argparse.ArgumentTypeError("max-ratio must be a positive finite number")
    return parsed


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="archive-audit", description="Audit ZIP/TAR metadata without extracting entries.")
    parser.add_argument("archive", help="path to an existing ZIP, TAR, or TAR.GZ archive")
    parser.add_argument("--max-ratio", type=_positive_float, default=100.0, help="flag entries above this compression ratio (default: 100)")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        report = audit_archive(args.archive, args.max_ratio)
    except (ArchiveAuditError, OSError, ValueError) as exc:
        print(f"archive-audit: {exc}", file=sys.stderr)
        return 2
    sys.stdout.write(report_json(report))
    return 1 if report["suspicious"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
