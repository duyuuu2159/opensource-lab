"""Command-line entry point for loglens."""

import argparse
import json
import sys

from .core import summarize_lines


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="loglens",
        description="Summarize JSON Lines logs by level.",
    )
    parser.add_argument("path", help="JSON Lines file path, or - to read stdin")
    parser.add_argument("--level", help="include only records matching this level")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    try:
        if args.path == "-":
            summary = summarize_lines(sys.stdin, args.level)
        else:
            with open(args.path, "r", encoding="utf-8") as source:
                summary = summarize_lines(source, args.level)
    except (OSError, UnicodeError) as exc:
        detail = exc.strerror if isinstance(exc, OSError) and exc.strerror else str(exc)
        print(f"loglens: error reading {args.path}: {detail}", file=sys.stderr)
        return 2

    print(json.dumps(summary, ensure_ascii=False, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())