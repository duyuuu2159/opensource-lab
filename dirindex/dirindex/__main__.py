"""Command-line entry point."""

import argparse
import json
import sys
from pathlib import Path

from .core import build_manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Create a deterministic file manifest.")
    parser.add_argument("directory", help="directory to index")
    parser.add_argument("--output", help="write JSON to this file instead of stdout")
    args = parser.parse_args(argv)
    try:
        entries = build_manifest(args.directory, args.output)
        payload = json.dumps(entries, indent=2, sort_keys=True) + "\n"
        if args.output:
            Path(args.output).write_text(payload, encoding="utf-8")
        else:
            sys.stdout.write(payload)
    except (OSError, ValueError) as exc:
        print(f"dirindex: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
