"""CLI for netrange."""
import argparse
import ipaddress
import json
import sys
from .core import run_query


def main(argv=None):
    parser = argparse.ArgumentParser(description="Calculate IP network details offline.")
    parser.add_argument("cidr", nargs="+", help="CIDR network or address/prefix")
    parser.add_argument("--collapse", action="store_true", help="merge overlapping/adjacent networks")
    parser.add_argument("--contains", metavar="ADDRESS", help="test whether any input network contains this IP")
    args = parser.parse_args(argv)
    try:
        result = run_query(args.cidr, args.collapse, args.contains)
    except (ValueError, TypeError) as exc:
        print(f"netrange: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
