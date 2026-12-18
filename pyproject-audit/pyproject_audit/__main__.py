"""Command line entry point for pyproject-audit."""
from __future__ import annotations

import argparse
import json
import sys
from .core import AuditInputError, audit_directory


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit Python project metadata and imports without importing project code.")
    parser.add_argument("directory", help="project directory to inspect")
    parser.add_argument("--recursive", action="store_true", help="find nested pyproject.toml files, skipping .git/.venv/build/dist")
    args = parser.parse_args(argv)
    try:
        result = audit_directory(args.directory, recursive=args.recursive)
    except AuditInputError as exc:
        error = {"error": exc.code}
        if exc.project is not None:
            error["path"] = exc.project
        print(json.dumps(error, ensure_ascii=False, sort_keys=True))
        return 2
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
    return 1 if result.get("summary", {}).get("findings", 0) or any(project["issues"] for project in result.get("projects", [])) else 0


if __name__ == "__main__":
    raise SystemExit(main())
