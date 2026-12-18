"""Command-line interface for semver-tool."""
import argparse
import json
import sys

from .core import bump, compare, parse, sort_versions


def build_parser():
    parser = argparse.ArgumentParser(prog="semver-tool", description="Parse, compare, sort, or bump SemVer 2.0.0 versions.")
    commands = parser.add_subparsers(dest="command", required=True)

    comparison = commands.add_parser("compare", help="compare precedence of two versions")
    comparison.add_argument("left")
    comparison.add_argument("right")

    sorting = commands.add_parser("sort", help="sort versions; read stdin when none are given or when passed -")
    sorting.add_argument("versions", nargs="*")

    bumping = commands.add_parser("bump", help="increment a version component")
    bumping.add_argument("version")
    bumping.add_argument("part", choices=("major", "minor", "patch"))
    bumping.add_argument("--prerelease", metavar="ID", help="append valid prerelease identifiers, e.g. rc.1")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        if args.command == "compare":
            order = compare(args.left, args.right)
            result = {"left": args.left, "right": args.right, "precedence": order}
            print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
            return 0
        if args.command == "sort":
            if args.versions and args.versions != ["-"]:
                values = args.versions
            else:
                text = sys.stdin.read()
                values = text.splitlines()
            ordered = sort_versions(value.strip() for value in values if value.strip())
            for value in ordered:
                print(value)
            return 0
        print(bump(args.version, args.part, args.prerelease))
        return 0
    except (TypeError, ValueError) as exc:
        print(f"semver-tool: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
