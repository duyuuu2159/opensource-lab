"""Recursive structural JSON comparison."""

import re
from collections.abc import Iterable
from typing import Any


def _pointer(parent: str, token: str) -> str:
    escaped = token.replace("~", "~0").replace("/", "~1")
    return f"{parent}/{escaped}"


def validate_pointer(pointer: str) -> str:
    """Check a plain (not URI-fragment) JSON Pointer, including the root."""
    if not isinstance(pointer, str):
        raise TypeError("JSON Pointer 必须是字符串")
    if pointer and not pointer.startswith("/"):
        raise ValueError("JSON Pointer 必须为空或以 / 开头")
    if re.search(r"~(?![01])", pointer):
        raise ValueError("JSON Pointer 中 ~ 只能写成 ~0 或 ~1")
    return pointer


def diff_json(
    left: Any, right: Any, *, ignore_paths: Iterable[str] = ()
) -> list[dict[str, Any]]:
    """Compare JSON values, skipping exact pointer targets and their subtrees."""
    if isinstance(ignore_paths, (str, bytes)):
        raise TypeError("ignore_paths 需要路径列表，例如 ['/meta/time']")
    ignored = frozenset(validate_pointer(p) for p in ignore_paths)
    changes: list[dict[str, Any]] = []
    missing = object()

    def walk(a: Any, b: Any, path: str) -> None:
        # Apply the same rule to additions, removals and paired values.
        if path in ignored:
            return
        if a is missing:
            changes.append({"path": path, "change": "added", "left": None, "right": b})
        elif b is missing:
            changes.append({"path": path, "change": "removed", "left": a, "right": None})
        elif isinstance(a, dict) and isinstance(b, dict):
            for key in sorted(a.keys() | b.keys()):
                walk(a.get(key, missing), b.get(key, missing), _pointer(path, key))
        elif isinstance(a, list) and isinstance(b, list):
            for index in range(max(len(a), len(b))):
                walk(
                    a[index] if index < len(a) else missing,
                    b[index] if index < len(b) else missing,
                    _pointer(path, str(index)),
                )
        else:
            both_numbers = type(a) in (int, float) and type(b) in (int, float)
            if (type(a) is not type(b) and not both_numbers) or a != b:
                changes.append({"path": path, "change": "changed", "left": a, "right": b})

    walk(left, right, "")
    return changes
