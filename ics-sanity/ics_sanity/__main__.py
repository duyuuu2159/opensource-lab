"""Command-line interface for ics_sanity."""
from __future__ import annotations

import argparse
from pathlib import Path
import sys
from typing import Sequence, TextIO

from .core import DEFAULT_MAX_LINE_OCTETS, __version__, check_ics, report_json


def _positive_int(value: str) -> int:
    try:
        number = int(value, 10)
    except ValueError:
        raise argparse.ArgumentTypeError("must be a positive integer") from None
    if number <= 0:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return number


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ics-sanity",
        description="Check iCalendar structure, required properties, dates, and RRULE basics offline.",
    )
    parser.add_argument("file", nargs="?", default="-", help="UTF-8 iCalendar file, or - for standard input (default)")
    parser.add_argument(
        "--max-line-octets", type=_positive_int, default=DEFAULT_MAX_LINE_OCTETS,
        help="warn when an unfolded logical content line exceeds this many UTF-8 octets (default: 75)",
    )
    parser.add_argument("--version", action="version", version="%(prog)s " + __version__)
    return parser


def _read_stdin(stream: TextIO) -> str:
    binary = getattr(stream, "buffer", None)
    data = binary.read() if binary is not None else stream.read()
    if isinstance(data, bytes):
        return data.decode("utf-8-sig")
    if not isinstance(data, str):
        raise OSError("stdin did not return text or bytes")
    return data[1:] if data.startswith("\ufeff") else data


def main(
    argv: Sequence[str] | None = None,
    *,
    stdin: TextIO | None = None,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
) -> int:
    args = build_parser().parse_args(argv)
    stdin = sys.stdin if stdin is None else stdin
    stdout = sys.stdout if stdout is None else stdout
    stderr = sys.stderr if stderr is None else stderr
    source = "<stdin>" if args.file == "-" else args.file
    try:
        if args.file == "-":
            text = _read_stdin(stdin)
        else:
            text = Path(args.file).read_bytes().decode("utf-8-sig")
        report = check_ics(text, source=source, max_line_octets=args.max_line_octets)
        payload = report_json(report) + "\n"
    except (OSError, UnicodeError) as exc:
        print(f"ics-sanity: cannot read input: {type(exc).__name__}", file=stderr)
        return 2
    try:
        binary = getattr(stdout, "buffer", None)
        if binary is not None:
            binary.write(payload.encode("utf-8"))
            binary.flush()
        else:
            stdout.write(payload)
            flush = getattr(stdout, "flush", None)
            if flush is not None:
                flush()
    except OSError:
        print("ics-sanity: cannot write output", file=stderr)
        return 2
    return 1 if report["findings"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
