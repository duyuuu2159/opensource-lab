"""Test helper for creating real entries that trigger path findings."""

from __future__ import annotations

import os
import unittest
from pathlib import Path

from pathlint import COMPONENT_TOO_LONG, TRAILING_SPACE_OR_DOT, lint_relative_path


def make_risky_file(directory: Path) -> tuple[str, str]:
    """Create one real file whose name lint_relative_path reports.

    Reserved device names and most forbidden characters cannot be created
    reliably on Windows, so those rules are covered by pure tests. A long
    multi-byte name is a real finding there; POSIX filesystems instead accept
    a trailing period on an ordinary temporary file.
    """
    if os.name == "nt":
        candidates = [
            ("中" * 86, COMPONENT_TOO_LONG),
            ("😀" * 64, COMPONENT_TOO_LONG),
        ]
    else:
        candidates = [
            ("trailing.", TRAILING_SPACE_OR_DOT),
            ("trailing ", TRAILING_SPACE_OR_DOT),
        ]
    for name, expected_code in candidates:
        target = directory / name
        try:
            with open(target, "w", encoding="utf-8", newline="") as stream:
                stream.write("risky")
        except OSError:
            continue
        if name not in os.listdir(directory):
            continue
        findings = lint_relative_path(name)
        if [finding.code for finding in findings] == [expected_code]:
            return name, expected_code
    raise unittest.SkipTest("filesystem rejects or rewrites candidate non-portable names")
