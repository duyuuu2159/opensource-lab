"""Command-line entry point for har-lens."""
from __future__ import annotations

import argparse
import io
from pathlib import Path
import sys
from typing import Sequence

from .core import HarLensError, analyze_har, parse_har, render_report


def _non_negative_int(value: str) -> int:
    try:
        number = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("must be a non-negative integer") from None
    if number < 0:
        raise argparse.ArgumentTypeError("must be a non-negative integer")
    return number


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="har-lens",
        description="Summarize HAR 1.2 timing and status counts without exposing captured secrets.",
    )
    parser.add_argument("path", nargs="?", default="-", help="HAR file path, or - for standard input")
    parser.add_argument("--top", type=_non_negative_int, default=10, help="number of slowest requests to include (default: 10)")
    parser.add_argument("--slowest", dest="top", type=_non_negative_int, help="alias for --top")
    parser.add_argument(
        "--include-query-names",
        action="store_true",
        help="include sorted query parameter names, never their values",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.path == "-":
            stream = sys.stdin
            buffer = getattr(stream, "buffer", None)
            data = buffer.read() if buffer is not None else stream.read()
        else:
            data = Path(args.path).read_bytes()
        report = analyze_har(
            parse_har(data),
            top=args.top,
            include_query_names=args.include_query_names,
        )
        # Render and validate the complete document before writing any output.
        payload = render_report(report)
    except HarLensError as exc:
        print(f"har-lens: {exc}", file=sys.stderr)
        return 2
    except (OSError, UnicodeError) as exc:
        print(f"har-lens: cannot read input: {type(exc).__name__}", file=sys.stderr)
        return 2
    try:
        # Write UTF-8 bytes where possible so Windows text-mode newline
        # translation cannot change the deterministic LF-only JSON format.
        stdout = sys.stdout
        buffer = getattr(stdout, "buffer", None)
        if buffer is not None and hasattr(buffer, "write"):
            buffer.write(payload.encode("utf-8"))
            buffer.flush()
        else:
            stdout.write(payload)
    except (OSError, UnicodeError, AttributeError):
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
