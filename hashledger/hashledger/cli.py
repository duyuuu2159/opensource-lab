"""Command-line interface for hashledger."""
import argparse
import json
import sys
from .core import verify_manifest, write_manifest


def main(argv=None):
    parser = argparse.ArgumentParser(prog="hashledger", description="Create or verify SHA-256 file manifests.")
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("create", help="write a manifest for a directory")
    create.add_argument("root")
    create.add_argument("--output", required=True)
    verify = commands.add_parser("verify", help="verify files against a manifest")
    verify.add_argument("root")
    verify.add_argument("manifest")
    args = parser.parse_args(argv)
    try:
        if args.command == "create":
            document = write_manifest(args.root, args.output)
            print(json.dumps({"created": len(document["files"]), "manifest": args.output}, ensure_ascii=False, sort_keys=True))
            return 0
        report = verify_manifest(args.root, args.manifest)
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"hashledger: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2))
    return 1 if report["summary"]["changed"] or report["summary"]["missing"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
