"""Command-line interface for cronoscope."""
from __future__ import annotations
import argparse
import json
import sys
from .core import (CronError, explain_expression, next_schedule, parse_expression)

def _parser():
    parser = argparse.ArgumentParser(prog="cronoscope", description="Validate, explain, and project five-field cron schedules offline.")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, help_text in (("validate", "validate an expression"), ("explain", "expand fields as JSON")):
        sub = commands.add_parser(name, help=help_text)
        sub.add_argument("expression", help="quoted five-field cron expression")
    nxt = commands.add_parser("next", help="list upcoming runs strictly after --from")
    nxt.add_argument("expression")
    nxt.add_argument("--from", dest="start", default="2000-01-01T00:00", help="local start time as YYYY-MM-DDTHH:MM")
    nxt.add_argument("--count", type=int, default=1, help="number of occurrences (default: 1)")
    nxt.add_argument("--timezone", default="+08:00", help="fixed UTC offset such as +08:00")
    return parser

def main(argv=None):
    args = _parser().parse_args(argv)
    try:
        if args.command == "validate":
            parsed = parse_expression(args.expression)
            print(json.dumps({"valid": True, "expression": parsed.source, "normalized": parsed.normalized}, ensure_ascii=False, sort_keys=True, indent=2))
        elif args.command == "explain":
            print(json.dumps(explain_expression(args.expression), ensure_ascii=False, sort_keys=True, indent=2))
        else:
            result = next_schedule(args.expression, args.start, args.count, args.timezone)
            result["occurrences"] = [item.isoformat() for item in result["occurrences"]]
            print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
    except (CronError, ValueError, OverflowError) as exc:
        print(f"cronoscope: {exc}", file=sys.stderr)
        return 2
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
