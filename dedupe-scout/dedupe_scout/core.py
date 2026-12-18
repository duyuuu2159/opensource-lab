"""Core duplicate-file scanning logic."""

import hashlib
from collections import defaultdict
from pathlib import Path


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def find_duplicates(root: str | Path, min_size: int = 1) -> list[dict[str, object]]:
    """Return deterministic groups of files with matching content."""
    base = Path(root)
    if min_size < 0:
        raise ValueError("min_size must be non-negative")
    if base.is_symlink():
        raise ValueError("root directory must not be a symlink")
    if not base.is_dir():
        raise NotADirectoryError(str(base))

    groups: dict[tuple[str, int], list[str]] = defaultdict(list)
    for path in sorted(base.rglob("*"), key=lambda item: item.as_posix().casefold()):
        if path.is_symlink() or not path.is_file():
            continue
        try:
            size = path.stat().st_size
            if size < min_size:
                continue
            digest = _sha256(path)
        except OSError as exc:
            raise OSError(f"cannot read {path}: {exc}") from exc
        groups[(digest, size)].append(path.relative_to(base).as_posix())

    return [
        {"sha256": digest, "size": size, "files": sorted(files)}
        for (digest, size), files in sorted(groups.items())
        if len(files) > 1
    ]
