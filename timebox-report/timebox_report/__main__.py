"""CLI for timebox-report."""
import argparse
import json
import sys
from .core import build_report


def main(argv=None):
    parser = argparse.ArgumentParser(description="Summarize CSV time intervals without modifying input.")
    parser.add_argument("file", help="CSV file with start,end,project headers")
    parser.add_argument("--timezone", default="+08:00", help="fixed offset used for naive timestamps and date grouping")
    args = parser.parse_args(argv)
    try:
        report = build_report(args.file, args.timezone)
    except (OSError, UnicodeError, ValueError) as exc:
        print(f"timebox-report: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2))
    return 1 if report["invalid_rows"] or report["overlaps"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
