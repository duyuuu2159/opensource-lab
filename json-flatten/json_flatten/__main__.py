"""Command-line entry point for json-flatten."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from .core import dumps_lines, loads_json


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="json-flatten",
        description="Flatten JSON into deterministic JSON Lines with JSON Pointer paths.",
    )
    parser.add_argument("source", help="JSON file to read, or - for standard input")
    parser.add_argument("--version", action="version", version="%(prog)s 1.0.0")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        text = sys.stdin.read() if args.source == "-" else Path(args.source).expanduser().read_text(encoding="utf-8-sig")
        value = loads_json(text)
        output = dumps_lines(value)
    except json.JSONDecodeError as exc:
        print(f"json-flatten: invalid JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}", file=sys.stderr)
        return 2
    except (OSError, UnicodeError, ValueError, RecursionError) as exc:
        print(f"json-flatten: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    sys.stdout.write(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
