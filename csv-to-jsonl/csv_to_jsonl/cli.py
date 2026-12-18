"""Command line interface for csv-to-jsonl."""
from __future__ import annotations

import argparse
import os
import sys
import tempfile
from pathlib import Path

from .core import CsvToJsonlError, convert_text


def _delimiter(value: str) -> str:
    if len(value) != 1 or value in {"\r", "\n", "\0", '"'}:
        raise argparse.ArgumentTypeError("delimiter must be one character other than CR, LF, NUL, or double quote")
    return value


def _read_source(source: str) -> tuple[str, Path | None]:
    if source == "-":
        return sys.stdin.read(), None
    path = Path(source).expanduser()
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        return stream.read(), path.resolve(strict=True)


def _write_atomically(destination: Path, content: str) -> None:
    target = destination.expanduser().absolute()
    temporary: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="",
            prefix=".csv-to-jsonl-", suffix=".tmp",
            dir=target.parent, delete=False,
        ) as stream:
            temporary = stream.name
            stream.write(content)
            stream.flush()
        os.replace(temporary, target)
        temporary = None
    finally:
        if temporary is not None:
            try:
                os.unlink(temporary)
            except FileNotFoundError:
                pass


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="csv-to-jsonl",
        description="Validate a UTF-8 CSV file and emit one JSON object per row.",
    )
    parser.add_argument("source", help="CSV file path, or - to read stdin")
    parser.add_argument("--delimiter", type=_delimiter, default=",", help="one-character CSV delimiter (default: comma)")
    parser.add_argument("--output", help="write JSONL to this path instead of stdout")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        text, source_path = _read_source(args.source)
        jsonl = convert_text(text, args.delimiter)
        if args.output is not None:
            target = Path(args.output).expanduser().absolute()
            if source_path is not None and target.resolve(strict=False) == source_path:
                raise CsvToJsonlError("output path must differ from the input file")
            _write_atomically(target, jsonl)
        else:
            sys.stdout.write(jsonl)
    except (OSError, UnicodeError, CsvToJsonlError) as exc:
        print(f"csv-to-jsonl: {exc}", file=sys.stderr)
        return 2
    return 0
