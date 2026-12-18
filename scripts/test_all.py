"""Run every project test suite with temporary data kept under this checkout."""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / ".artifacts"
TEMP = ARTIFACTS / "tmp"


def main() -> int:
    TEMP.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env.update({"PYTHONDONTWRITEBYTECODE": "1", "TEMP": str(TEMP), "TMP": str(TEMP), "TMPDIR": str(TEMP)})
    projects = sorted(path for path in ROOT.iterdir() if path.is_dir() and (path / "pyproject.toml").is_file() and (path / "tests").is_dir())
    failures = []
    for project in projects:
        print(f"\n=== {project.name} ===", flush=True)
        result = subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-v"], cwd=project, env=env, check=False)
        if result.returncode:
            failures.append(project.name)
    print(f"\nProjects: {len(projects)}; failed: {len(failures)}")
    if failures:
        print("Failed projects: " + ", ".join(failures))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
