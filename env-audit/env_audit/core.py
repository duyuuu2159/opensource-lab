import re
from collections import defaultdict
from pathlib import Path

KEY_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

def parse(path):
    entries = []
    errors = []
    try:
        text = Path(path).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as exc:
        raise OSError(f"cannot read {Path(path).name}: {exc.__class__.__name__}") from None
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export") and len(line) > 6 and line[6].isspace():
            line = line[6:].lstrip()
        if "=" not in line:
            errors.append({"line": number, "kind": "missing_equals"})
            continue
        key = line.split("=", 1)[0].strip()
        if not KEY_RE.fullmatch(key):
            errors.append({"line": number, "kind": "invalid_key", "key": key})
            continue
        entries.append((key, number))
    return entries, errors

def audit(example_path, env_path):
    expected, expected_errors = parse(example_path)
    actual, actual_errors = parse(env_path)
    expected_keys = {k for k, _ in expected}
    actual_keys = {k for k, _ in actual}
    occurrences = defaultdict(list)
    for key, line in actual:
        occurrences[key].append(line)
    return {
        "missing": sorted(expected_keys - actual_keys),
        "extra": sorted(actual_keys - expected_keys),
        "duplicates": [{"key": k, "lines": v} for k, v in sorted(occurrences.items()) if len(v) > 1],
        "errors": [{"file": "example", **e} for e in expected_errors] + [{"file": "env", **e} for e in actual_errors],
    }
