"""Recursive structural JSON comparison."""

from typing import Any


def _pointer(parent: str, token: str) -> str:
    escaped = token.replace("~", "~0").replace("/", "~1")
    return f"{parent}/{escaped}"


def diff_json(left: Any, right: Any) -> list[dict[str, Any]]:
    """Return added, removed, and changed JSON values in path order."""
    changes: list[dict[str, Any]] = []

    def walk(a: Any, b: Any, path: str) -> None:
        if isinstance(a, dict) and isinstance(b, dict):
            for key in sorted(a.keys() | b.keys()):
                child = _pointer(path, key)
                if key not in a:
                    changes.append({"path": child, "change": "added", "left": None, "right": b[key]})
                elif key not in b:
                    changes.append({"path": child, "change": "removed", "left": a[key], "right": None})
                else:
                    walk(a[key], b[key], child)
        elif isinstance(a, list) and isinstance(b, list):
            for index in range(max(len(a), len(b))):
                child = _pointer(path, str(index))
                if index >= len(a):
                    changes.append({"path": child, "change": "added", "left": None, "right": b[index]})
                elif index >= len(b):
                    changes.append({"path": child, "change": "removed", "left": a[index], "right": None})
                else:
                    walk(a[index], b[index], child)
        elif (type(a) is not type(b) and not (type(a) in (int, float) and type(b) in (int, float))) or a != b:
            changes.append({"path": path, "change": "changed", "left": a, "right": b})

    walk(left, right, "")
    return changes
