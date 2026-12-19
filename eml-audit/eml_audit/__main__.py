"""Command-line interface for eml-audit."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any, Sequence

from .core import (
    EmailAuditError,
    MAX_ATTACHMENT_BYTES,
    __version__,
    audit_bytes,
    render_report,
)

EXIT_CLEAN = 0
EXIT_FINDINGS = 1
EXIT_ERROR = 2


def _positive_int(value: str) -> int:
    try:
        number = int(value, 10)
    except ValueError:
        raise argparse.ArgumentTypeError("must be a positive integer") from None
    if number < 1:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return number


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="eml-audit",
        description="Audit RFC 5322 .eml metadata offline without exposing attachment or body content.",
        allow_abbrev=False,
    )
    parser.add_argument("path", nargs="?", default="-", help="UTF-8 .eml input file, or '-' for stdin (default)")
    parser.add_argument(
        "--max-attachment-bytes",
        type=_positive_int,
        default=MAX_ATTACHMENT_BYTES,
        metavar="BYTES",
        help="warn when an attachment's decoded payload exceeds this many bytes (default: 20971520)",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def _read_input(path: str, stdin: Any) -> bytes:
    if path == "-":
        stream = getattr(stdin, "buffer", stdin)
        data = stream.read()
        if isinstance(data, str):
            return data.encode("utf-8")
        if isinstance(data, (bytes, bytearray, memoryview)):
            return bytes(data)
        raise TypeError("stdin did not return bytes or text")
    return Path(path).expanduser().read_bytes()


def main(
    argv: Sequence[str] | None = None,
    *,
    stdin: Any = None,
    stdout: Any = None,
    stderr: Any = None,
) -> int:
    """Run eml-audit, returning 0 clean, 1 findings, or 2 input/usage error."""
    stdin = sys.stdin if stdin is None else stdin
    stdout = sys.stdout if stdout is None else stdout
    stderr = sys.stderr if stderr is None else stderr
    args = build_parser().parse_args(argv)

    try:
        data = _read_input(args.path, stdin)
    except (OSError, UnicodeError, TypeError):
        print("eml-audit: could not read input", file=stderr)
        return EXIT_ERROR

    try:
        report = audit_bytes(data, max_attachment_bytes=args.max_attachment_bytes)
        payload = render_report(report)
    except (EmailAuditError, ValueError, UnicodeError, LookupError, TypeError):
        print("eml-audit: input is not a readable UTF-8 RFC 5322 message", file=stderr)
        return EXIT_ERROR

    try:
        binary = getattr(stdout, "buffer", None)
        if binary is not None:
            binary.write(payload.encode("utf-8"))
            binary.flush()
        else:
            stdout.write(payload)
    except (OSError, UnicodeError, ValueError):
        print("eml-audit: could not write output", file=stderr)
        return EXIT_ERROR
    return EXIT_FINDINGS if report["findings"] else EXIT_CLEAN


if __name__ == "__main__":
    raise SystemExit(main())
