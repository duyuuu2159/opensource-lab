"""Command-line entry point."""

import argparse
import json
import sys

from .core import plan_renames


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Preview filename changes without renaming files.")
    parser.add_argument("directory", help="directory to inspect")
    parser.add_argument("--prefix", default="", help="text to prepend to every filename")
    parser.add_argument("--suffix", default="", help="text to append after each full filename")
    args = parser.parse_args(argv)
    try:
        plan = plan_renames(args.directory, args.prefix, args.suffix)
    except (OSError, ValueError) as exc:
        print(f"rename-plan: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(plan, indent=2, sort_keys=True))
    return 1 if any(item["collision"] for item in plan) else 0


if __name__ == "__main__":
    raise SystemExit(main())
