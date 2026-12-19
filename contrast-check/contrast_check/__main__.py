"""Command-line entry point for ``python -m contrast_check`` and contrast-check."""

from __future__ import annotations

import argparse
import sys
from typing import Optional, Sequence

from .core import (
    ContrastCheckError,
    build_matrix,
    contrast_report,
    parse_color,
    read_palette,
    render_json,
)

EXIT_INPUT_ERROR = 2


def build_parser() -> argparse.ArgumentParser:
    """Construct the CLI parser without reading arguments or touching files."""
    parser = argparse.ArgumentParser(
        prog="contrast-check",
        description=("Offline WCAG 2.x contrast calculations with deterministic JSON output."),
        allow_abbrev=False,
    )
    commands = parser.add_subparsers(dest="command", required=True, metavar="{ratio,matrix}")

    ratio_parser = commands.add_parser(
        "ratio",
        help="calculate WCAG contrast for one foreground/background pair",
        description=("Calculate the contrast ratio and WCAG pass flags for FG drawn on BG."),
        allow_abbrev=False,
    )
    ratio_parser.add_argument("foreground", metavar="FG", help="foreground color as #RGB or #RRGGBB")
    ratio_parser.add_argument("background", metavar="BG", help="background color as #RGB or #RRGGBB")

    matrix_parser = commands.add_parser(
        "matrix",
        help="calculate every unordered pair of distinct palette colors",
        description=("Calculate every unordered pair of distinct palette colors. "
                     "Supply COLORS as arguments or read them from --file PATH."),
        allow_abbrev=False,
    )
    matrix_parser.add_argument("colors", metavar="COLORS", nargs="*", help="#RGB or #RRGGBB color values")
    matrix_parser.add_argument(
        "--file",
        metavar="PATH",
        help="read one color per line; blank lines and lines starting with ; are ignored",
    )
    return parser


def _write_error(message: str) -> None:
    """Write a concise diagnostic to stderr, never to stdout."""
    print(f"contrast-check: error: {message}", file=sys.stderr)


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Run the CLI and return an exit code; argparse may raise SystemExit(2)."""
    args = build_parser().parse_args(argv)
    try:
        if args.command == "ratio":
            # Validate and calculate both colors before emitting anything.
            payload = contrast_report(args.foreground, args.background)
        else:
            if args.file is not None and args.colors:
                _write_error("matrix accepts either COLORS or --file PATH, not both")
                return EXIT_INPUT_ERROR
            if args.file is None:
                if not args.colors:
                    _write_error("matrix requires COLORS or --file PATH (at least two distinct colors)")
                    return EXIT_INPUT_ERROR
                colors = [parse_color(value) for value in args.colors]
            else:
                colors = read_palette(args.file)
            payload = build_matrix(colors)
    except ContrastCheckError as exc:
        _write_error(str(exc))
        return EXIT_INPUT_ERROR

    sys.stdout.write(render_json(payload))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
