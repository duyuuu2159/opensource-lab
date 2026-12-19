"""Command-line entry point for ``python -m urlcanon``.

Exit status:
    0  all inputs succeeded and their JSON was written;
    2  an invalid URL, invalid JSON batch record, or invalid usage;
    1  an operating-system I/O failure.

Invalid-input output is all-or-nothing: results are buffered and nothing is
written to stdout unless every selected input was normalized successfully.
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any, Iterable, Mapping, TextIO

from . import __version__
from .core import (
    DEFAULT_TRACKING_PARAMS,
    InvalidURLError,
    normalize_urls,
    result_to_json,
)

EXIT_OK = 0
EXIT_IO_ERROR = 1
EXIT_INPUT_ERROR = 2
BATCH_FIELDS = frozenset({"url"})


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="urlcanon",
        description="Normalize URLs offline and strip tracking parameters.",
        epilog="Use exactly one input mode: positional URLs, --file PATH, or '-' for stdin. "
        "Invalid input exits 2 without emitting partial results.",
    )
    parser.add_argument("urls", nargs="*", metavar="URL", help="absolute URL(s) to normalize")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--file", metavar="PATH", action="append", default=None, help="read one URL per line from PATH ('-' reads plain lines from stdin)")
    parser.add_argument("--batch", action="store_true", help="read line-delimited JSON records from stdin '-' or --file PATH instead of plain URLs")
    parser.add_argument("--keep-userinfo", action="store_true", help="retain user:password@ in normalized URLs")
    parser.add_argument("--keep-tracking", action="store_true", help="retain default tracking parameters: utm_* " + ", ".join(sorted(DEFAULT_TRACKING_PARAMS)))
    parser.add_argument("--strip", metavar="PARAM", action="append", default=[], help="also remove this exact query key; repeatable")
    parser.add_argument("--keep", metavar="PARAM", action="append", default=[], help="never remove this exact query key; repeatable, overrides --strip and defaults")
    return parser


def _without_line_ending(raw_line: str) -> str:
    """Remove one trailing LF or CRLF; all other characters are kept."""
    if raw_line.endswith("\n"):
        raw_line = raw_line[:-1]
        if raw_line.endswith("\r"):
            raw_line = raw_line[:-1]
    return raw_line


def _load_plain_file(path: str) -> list[str]:
    """Read UTF-8 lines from PATH opened read-only; the file is never modified."""
    with open(path, "r", encoding="utf-8") as handle:
        return [_without_line_ending(line) for line in handle]


def _parse_batch_line(raw_line: str, line_number: int) -> str:
    """Validate one JSON object and return its 'url' string."""
    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate key")
            result[key] = value
        return result

    def reject_constant(value):
        raise ValueError("non-finite number")

    try:
        record = json.loads(raw_line, object_pairs_hook=unique_object, parse_constant=reject_constant)
    except (ValueError, RecursionError):
        raise InvalidURLError(f"line {line_number}: invalid JSON") from None
    if not isinstance(record, dict):
        raise InvalidURLError(f"line {line_number}: each JSON record must be an object")
    if set(record) != BATCH_FIELDS:
        raise InvalidURLError(f"line {line_number}: record must contain exactly the 'url' field")
    url = record["url"]
    if not isinstance(url, str):
        raise InvalidURLError(f"line {line_number}: the 'url' field must be a string")
    return url


def _render(results: Iterable[Mapping[str, Any]], *, json_lines: bool) -> str:
    """Build the whole output document before any of it is written."""
    serialized = [result_to_json(result) for result in results]
    if json_lines:
        return "".join(line + "\n" for line in serialized)
    if not serialized:
        return "[]\n"
    return "[\n" + ",\n".join(serialized) + "\n]\n"


def run(
    argv: list[str] | None = None,
    *,
    stdin: TextIO | None = None,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
) -> int:
    """Run the CLI against the supplied streams and return its exit status."""
    stdin = sys.stdin if stdin is None else stdin
    stdout = sys.stdout if stdout is None else stdout
    stderr = sys.stderr if stderr is None else stderr
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else EXIT_INPUT_ERROR

    if args.file is not None and len(args.file) != 1:
        parser.print_usage(stderr)
        print("urlcanon: --file must be given once", file=stderr)
        return EXIT_INPUT_ERROR
    file_path = args.file[0] if args.file else None
    modes = int(bool(args.urls)) + int(file_path is not None)
    if modes != 1:
        parser.print_usage(stderr)
        print("urlcanon: exactly one input mode is required: positional URL(s), --file PATH, or '-'", file=stderr)
        return EXIT_INPUT_ERROR
    stdin_positional = args.urls == ["-"]
    if "-" in args.urls and not stdin_positional:
        parser.print_usage(stderr)
        print("urlcanon: '-' must be the sole positional input", file=stderr)
        return EXIT_INPUT_ERROR
    stdin_plain = stdin_positional or file_path == "-"
    if args.batch and not (stdin_positional or file_path is not None):
        parser.print_usage(stderr)
        print("urlcanon: --batch reads line input from stdin '-' or --file PATH, not URL arguments", file=stderr)
        return EXIT_INPUT_ERROR

    try:
        if file_path is not None and file_path != "-":
            lines = _load_plain_file(file_path)
            if args.batch:
                urls = [_parse_batch_line(line, number) for number, line in enumerate(lines, 1)]
            else:
                urls = lines
        elif stdin_plain:
            lines = list(stdin)
            if args.batch:
                urls = [_parse_batch_line(_without_line_ending(line), number) for number, line in enumerate(lines, 1)]
            else:
                urls = [_without_line_ending(line) for line in lines]
        else:
            urls = list(args.urls)

        if args.batch:
            from .core import normalize_url
            results = []
            for number, url in enumerate(urls, 1):
                try:
                    results.append(normalize_url(
                        url, keep_userinfo=args.keep_userinfo, keep_tracking=args.keep_tracking,
                        strip=args.strip, keep=args.keep, input_index=number - 1,
                    ))
                except InvalidURLError as exc:
                    raise InvalidURLError(f"line {number}: {exc}") from None
        else:
            results = normalize_urls(
                urls,
                keep_userinfo=args.keep_userinfo,
                keep_tracking=args.keep_tracking,
                strip=args.strip,
                keep=args.keep,
            )
        text = _render(results, json_lines=args.batch)
    except InvalidURLError as exc:
        print(f"urlcanon: error: {exc}", file=stderr)
        return EXIT_INPUT_ERROR
    except UnicodeError:
        # UnicodeDecodeError is a ValueError, so it must be handled first.
        print("urlcanon: error: input is not valid UTF-8 text", file=stderr)
        return EXIT_INPUT_ERROR
    except ValueError as exc:
        # Raised only for an empty/ill-typed --strip or --keep option value.
        print(f"urlcanon: error: invalid option value: {exc}", file=stderr)
        return EXIT_INPUT_ERROR
    except OSError as exc:
        print(f"urlcanon: error: input/output failure: {exc}", file=stderr)
        return EXIT_IO_ERROR

    try:
        binary = getattr(stdout, "buffer", None)
        if binary is not None:
            binary.write(text.encode("utf-8"))
            binary.flush()
        else:
            stdout.write(text)
            stdout.flush()
    except OSError as exc:
        print(f"urlcanon: error: output failure: {exc}", file=stderr)
        return EXIT_IO_ERROR
    return EXIT_OK


def main() -> None:
    raise SystemExit(run())


if __name__ == "__main__":
    main()
