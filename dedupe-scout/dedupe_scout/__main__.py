"""Command-line entry point."""

import argparse
import json
import sys

from .core import find_duplicates


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Find identical files without changing them.")
    parser.add_argument("directory", help="directory to scan")
    parser.add_argument("--min-size", type=int, default=1, help="ignore files smaller than this many bytes")
    args = parser.parse_args(argv)
    try:
        groups = find_duplicates(args.directory, args.min_size)
    except (OSError, ValueError) as exc:
        print(f"dedupe-scout: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(groups, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
