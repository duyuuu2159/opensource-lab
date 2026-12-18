"""Core deterministic directory-manifest logic."""

import hashlib
import os
from pathlib import Path

_IGNORED_DIRS = {".git", "__pycache__"}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_manifest(root: str | Path, output: str | Path | None = None) -> list[dict[str, object]]:
    """Return sorted path, size, and SHA-256 entries for regular files."""
    original = Path(root)
    if original.is_symlink():
        raise ValueError("root directory must not be a symlink")
    base = original.resolve()
    if not base.is_dir():
        raise NotADirectoryError(str(base))
    output_path = Path(output).resolve() if output is not None else None
    entries: list[dict[str, object]] = []

    def raise_walk_error(error: OSError) -> None:
        raise error

    for current, directories, filenames in os.walk(base, topdown=True, followlinks=False, onerror=raise_walk_error):
        current_path = Path(current)
        directories[:] = sorted(
            name for name in directories
            if name not in _IGNORED_DIRS and not (current_path / name).is_symlink()
        )
        for name in sorted(filenames):
            path = current_path / name
            if path.is_symlink() or not path.is_file():
                continue
            if output_path is not None and path.resolve() == output_path:
                continue
            try:
                size = path.stat().st_size
                digest = _sha256(path)
            except OSError as exc:
                raise OSError(f"cannot read {path}: {exc}") from exc
            entries.append({
                "path": path.relative_to(base).as_posix(),
                "size": size,
                "sha256": digest,
            })
    return sorted(entries, key=lambda item: str(item["path"]).casefold())
