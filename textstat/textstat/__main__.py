"""CLI for textstat."""
import argparse
import json
import sys
from pathlib import Path
from .core import analyze_text


def main(argv=None):
    parser = argparse.ArgumentParser(description="Count Unicode text characteristics.")
    parser.add_argument("path", help="UTF-8 text file or - for stdin")
    parser.add_argument("--top", type=int, default=10, help="number of frequent words to include")
    args = parser.parse_args(argv)
    try:
        if args.top < 0:
            raise ValueError("--top must be non-negative")
        text = sys.stdin.read() if args.path == "-" else Path(args.path).read_text(encoding="utf-8-sig")
        report = analyze_text(text, args.top)
    except (OSError, UnicodeError, ValueError) as exc:
        print(f"textstat: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
