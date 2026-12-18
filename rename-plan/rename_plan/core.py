"""Read-only batch rename planning."""

from collections import Counter
from pathlib import Path
import stat


def _is_link(path: Path) -> bool:
    info = path.lstat()
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, "st_file_attributes", 0) & 0x400)


def _validate_name(name: str) -> None:
    forbidden = set('<>:"/\\|?*')
    reserved = {"CON", "PRN", "AUX", "NUL"} | {f"{prefix}{n}" for prefix in ("COM", "LPT") for n in range(1, 10)}
    if (not name or name.endswith((" ", ".")) or name in {".", ".."}
            or any(char in forbidden or ord(char) < 32 for char in name)
            or name.split(".", 1)[0].upper() in reserved):
        raise ValueError(f"invalid destination filename: {name!r}")


def plan_renames(directory: str | Path, prefix: str = "", suffix: str = "") -> list[dict[str, object]]:
    """Plan direct-file name changes without performing any filesystem writes."""
    root = Path(directory)
    if _is_link(root):
        raise ValueError("root must not be a symlink or reparse point")
    if not root.is_dir():
        raise NotADirectoryError(str(root))
    all_entries = list(root.iterdir())
    sources = sorted(
        (path for path in all_entries if not _is_link(path) and stat.S_ISREG(path.stat().st_mode)),
        key=lambda path: (path.name.casefold(), path.name),
    )
    targets = [prefix + path.name + suffix for path in sources]
    for name in targets:
        _validate_name(name)
    target_counts = Counter(name.casefold() for name in targets)
    existing: dict[str, list[Path]] = {}
    for path in all_entries:
        existing.setdefault(path.name.casefold(), []).append(path)
    plan: list[dict[str, object]] = []
    for source, destination_name in zip(sources, targets):
        collision = target_counts[destination_name.casefold()] > 1
        if any(other.name != source.name for other in existing.get(destination_name.casefold(), [])):
            collision = True
        plan.append({
            "source": source.name,
            "destination": destination_name,
            "collision": collision,
        })
    return plan
