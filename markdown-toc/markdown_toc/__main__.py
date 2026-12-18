"""CLI for markdown-toc."""
import argparse
import sys
from pathlib import Path
from .core import render_toc, update_document


def main(argv=None):
    parser = argparse.ArgumentParser(description="Generate a GitHub-style TOC from Markdown headings.")
    parser.add_argument("source", help="Markdown source file")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--output", help="write an annotated copy to this new path")
    mode.add_argument("--replace", action="store_true", help="replace or append TOC markers in the source file")
    args = parser.parse_args(argv)
    source = Path(args.source)
    try:
        original = source.read_text(encoding="utf-8-sig")
        if args.replace:
            source.write_text(update_document(original), encoding="utf-8", newline="\n")
        elif args.output:
            output = Path(args.output)
            if output.resolve(strict=False) == source.resolve(strict=False):
                raise ValueError("--output must not overwrite the source file")
            output.write_text(update_document(original), encoding="utf-8", newline="\n")
        else:
            toc = render_toc(original)
            if toc:
                sys.stdout.write(toc + "\n")
    except (OSError, UnicodeError, ValueError) as exc:
        print(f"markdown-toc: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
