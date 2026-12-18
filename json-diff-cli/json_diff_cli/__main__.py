"""Command-line entry point."""

import argparse
import json
import sys
from pathlib import Path

from .core import diff_json


def _reject_constant(value: str) -> None:
    raise ValueError(f"invalid JSON constant: {value}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compare JSON files structurally.")
    parser.add_argument("left", help="left JSON file")
    parser.add_argument("right", help="right JSON file")
    args = parser.parse_args(argv)
    try:
        left = json.loads(Path(args.left).read_text(encoding="utf-8-sig"), parse_constant=_reject_constant)
        right = json.loads(Path(args.right).read_text(encoding="utf-8-sig"), parse_constant=_reject_constant)
        changes = diff_json(left, right)
    except (OSError, ValueError, RecursionError) as exc:
        print(f"json-diff: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(changes, indent=2, sort_keys=True))
    return 1 if changes else 0


if __name__ == "__main__":
    raise SystemExit(main())
