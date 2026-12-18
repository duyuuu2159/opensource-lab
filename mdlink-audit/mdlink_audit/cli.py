"""Command-line interface for mdlink-audit."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from . import __version__
from .core import audit_path


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mdlink-audit",
        description="Check Markdown inline links for missing local files. No network requests are made.",
    )
    parser.add_argument("path", help="Markdown file or directory to scan recursively")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    selected = Path(args.path).expanduser()
    if not selected.exists():
        parser.error(f"path does not exist: {selected}")
    if not (selected.is_file() or selected.is_dir()):
        parser.error(f"path is not a file or directory: {selected}")
    if selected.is_file() and selected.suffix.casefold() != ".md":
        parser.error(f"expected a .md file or directory: {selected}")

    try:
        findings = audit_path(selected)
    except OSError as exc:
        parser.error(f"could not read Markdown input: {exc}")

    json.dump([finding.as_dict() for finding in findings], sys.stdout, ensure_ascii=False, indent=2, sort_keys=True)
    sys.stdout.write("\n")
    return 1 if findings else 0
