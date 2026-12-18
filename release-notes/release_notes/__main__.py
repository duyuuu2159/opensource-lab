"""CLI for release-notes."""
import argparse
import json
import sys
from pathlib import Path
from .core import parse_input, render_json, render_markdown


def main(argv=None):
    parser = argparse.ArgumentParser(description="Generate offline release notes from commit subjects.")
    parser.add_argument("source", help="commit text/JSON file, or - for stdin")
    parser.add_argument("--version", help="release version label")
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    args = parser.parse_args(argv)
    try:
        text = sys.stdin.read() if args.source == "-" else Path(args.source).read_text(encoding="utf-8-sig")
        records = parse_input(text)
    except (OSError, UnicodeError, ValueError) as exc:
        print(f"release-notes: {exc}", file=sys.stderr)
        return 2
    if args.format == "json":
        print(json.dumps(render_json(records, args.version), ensure_ascii=False, sort_keys=True, indent=2))
    else:
        sys.stdout.write(render_markdown(records, args.version))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
