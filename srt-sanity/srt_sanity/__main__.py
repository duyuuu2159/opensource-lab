"""Command-line interface for srt-sanity."""
from __future__ import annotations
import argparse
from pathlib import Path
import sys
from .core import DEFAULT_CPS_LIMIT, __version__, check_srt, report_json

def _positive(value: str) -> int:
    try:
        number = int(value, 10)
    except ValueError:
        raise argparse.ArgumentTypeError("must be a positive integer") from None
    if number <= 0:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return number

def build_parser():
    parser = argparse.ArgumentParser(prog="srt-sanity", description="Statically validate SubRip subtitle structure and timing offline.")
    parser.add_argument("file", nargs="?", default="-", help="UTF-8 .srt file, or - for stdin")
    parser.add_argument("--check-cps", action="store_true", help="enable subtitle reading-speed warnings")
    parser.add_argument("--cps-limit", type=_positive, default=DEFAULT_CPS_LIMIT, help="minimum characters per second to warn about with --check-cps (default: 25)")
    parser.add_argument("--version", action="version", version="%(prog)s " + __version__)
    return parser

def _read_input(name, stream):
    if name != "-":
        return Path(name).read_bytes().decode("utf-8-sig")
    binary = getattr(stream, "buffer", None)
    data = binary.read() if binary is not None else stream.read()
    if isinstance(data, bytes):
        return data.decode("utf-8-sig")
    if isinstance(data, str):
        return data[1:] if data.startswith("\ufeff") else data
    raise OSError("stdin did not return text or bytes")

def main(argv=None, *, stdin=None, stdout=None, stderr=None):
    args = build_parser().parse_args(argv)
    stream_in = sys.stdin if stdin is None else stdin
    stream_out = sys.stdout if stdout is None else stdout
    stream_err = sys.stderr if stderr is None else stderr
    source = "<stdin>" if args.file == "-" else args.file
    try:
        text = _read_input(args.file, stream_in)
        report = check_srt(text, source=source, check_cps=args.check_cps, cps_limit=args.cps_limit)
        payload = report_json(report)
    except (OSError, UnicodeError, ValueError) as exc:
        print(f"srt-sanity: cannot read input: {type(exc).__name__}", file=stream_err)
        return 2
    binary = getattr(stream_out, "buffer", None)
    if binary is not None and hasattr(binary, "write"):
        binary.write(payload.encode("utf-8"))
        binary.flush()
    else:
        stream_out.write(payload)
    return 1 if report["findings"] else 0

if __name__ == "__main__":
    raise SystemExit(main())
