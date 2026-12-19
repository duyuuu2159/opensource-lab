"""Command-line entry point for ``python -m html_sanity``."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import List, Optional, Sequence, Tuple

from . import __version__
from .core import check_sources

EXIT_CLEAN = 0
EXIT_FINDINGS = 1
EXIT_READ_ERROR = 2


def _read_inputs(names: Sequence[str]) -> Tuple[List[Tuple[str, str]], List[Tuple[str, BaseException]]]:
    """Read named files, or stdin for ``-``, as strict UTF-8 text."""
    sources: List[Tuple[str, str]] = []
    errors: List[Tuple[str, BaseException]] = []
    stdin_cache: Optional[str] = None
    stdin_failed = False
    for name in names:
        if name == "-":
            if stdin_failed:
                continue
            if stdin_cache is None:
                try:
                    stdin_cache = sys.stdin.read()
                except (OSError, UnicodeError) as exc:
                    stdin_failed = True
                    errors.append(("<stdin>", exc))
                    continue
            sources.append(("<stdin>", stdin_cache))
            continue
        try:
            text = Path(name).read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            errors.append((name, exc))
        else:
            sources.append((name, text))
    return sources, errors


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="html-sanity",
        description="Static HTML sanity checks: explicit tag pairing, duplicate ids/attributes, image alt text, language, headings, and links.",
    )
    parser.add_argument("--version", action="version", version="%(prog)s " + __version__)
    parser.add_argument(
        "files",
        nargs="*",
        metavar="FILE",
        help="HTML file to check; omit FILE or pass - to read UTF-8 HTML from stdin",
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    names: Sequence[str] = args.files or ["-"]
    sources, errors = _read_inputs(names)
    if errors:
        for name, exc in errors:
            print("html-sanity: error reading {0}: {1}".format(name, exc), file=sys.stderr)
        return EXIT_READ_ERROR
    report = check_sources(sources)
    sys.stdout.write(json.dumps(report, indent=2, ensure_ascii=True) + "\n")
    return EXIT_FINDINGS if report["findings"] else EXIT_CLEAN


if __name__ == "__main__":
    raise SystemExit(main())
