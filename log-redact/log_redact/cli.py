"""Command-line interface for log-redact."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from .core import (
    DEFAULT_REPLACEMENT,
    RULE_NAMES,
    RuleConfigurationError,
    compile_custom_patterns,
    redact_json,
    redact_text,
 )


def _reject_constant(value: str) -> None:
    raise ValueError(f"invalid JSON constant: {value}")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="log-redact",
        description="Redact common credentials from UTF-8 text without network access.",
    )
    parser.add_argument("source", help="UTF-8 text file, or - for stdin")
    parser.add_argument("--json", action="store_true", dest="json_mode", help="parse and redact JSON values while preserving its data structure")
    parser.add_argument("--output", help="write redacted output to this path instead of stdout")
    parser.add_argument("--disable", action="append", choices=RULE_NAMES, default=[], metavar="RULE", help="disable one built-in rule; repeatable")
    parser.add_argument("--custom", action="append", default=[], metavar="NAME=REGEX", help="add a repeatable custom regex rule")
    parser.add_argument("--replacement", default=DEFAULT_REPLACEMENT, help="replacement text for every match")
    return parser


def _read_source(source: str) -> str:
    if source == "-":
        return sys.stdin.read()
    return Path(source).read_text(encoding="utf-8-sig")


def _render(text: str, *, json_mode: bool, disabled: list[str], custom, replacement: str) -> str:
    if not json_mode:
        return redact_text(text, disabled_rules=disabled, custom_patterns=custom, replacement=replacement)
    value = json.loads(text, parse_constant=_reject_constant)
    redacted = redact_json(value, disabled_rules=disabled, custom_patterns=custom, replacement=replacement)
    return json.dumps(redacted, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        custom = compile_custom_patterns(args.custom)
        original = _read_source(args.source)
        rendered = _render(original, json_mode=args.json_mode, disabled=args.disable, custom=custom, replacement=args.replacement)
        if args.output:
            target = Path(args.output).expanduser()
            source_path = None if args.source == "-" else Path(args.source).expanduser()
            if source_path is not None and target.resolve(strict=False) == source_path.resolve(strict=False):
                raise ValueError("output path must differ from source")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(rendered, encoding="utf-8", newline="\n")
        else:
            sys.stdout.write(rendered)
    except (OSError, UnicodeError, ValueError, TypeError, RuleConfigurationError) as exc:
        print(f"log-redact: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
