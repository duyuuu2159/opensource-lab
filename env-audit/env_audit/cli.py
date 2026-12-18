import argparse
import json
import sys
from .core import audit

def main(argv=None):
    parser = argparse.ArgumentParser(prog="env_audit", description="Compare .env keys without printing values.")
    parser.add_argument("--example", default=".env.example", help="template file (default: .env.example)")
    parser.add_argument("--env", default=".env", help="actual env file (default: .env)")
    parser.add_argument("--json", action="store_true", help="emit JSON containing key names and line numbers only")
    args = parser.parse_args(argv)
    try:
        result = audit(args.example, args.env)
    except OSError as exc:
        print(f"env_audit: {exc}", file=sys.stderr)
        return 2
    problems = bool(result["missing"] or result["extra"] or result["duplicates"] or result["errors"])
    if args.json:
        print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    elif problems:
        for kind in ("missing", "extra", "duplicates", "errors"):
            if result[kind]:
                print(f"{kind}: {result[kind]}")
    else:
        print("Environment keys match the template.")
    return 1 if problems else 0

if __name__ == "__main__":
    raise SystemExit(main())
