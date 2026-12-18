"""Create and verify SHA-256 manifests without following links."""
import hashlib
import json
import os
import stat
from pathlib import Path, PurePosixPath, PureWindowsPath

FORMAT_VERSION = 1


def _is_link_or_junction(path):
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode):
        return True
    if getattr(info, "st_file_attributes", 0) & 0x400:
        return True
    checker = getattr(os.path, "isjunction", None)
    return bool(checker(path)) if checker else False


def _sha256(path):
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            size += len(chunk)
            digest.update(chunk)
    return size, digest.hexdigest()


def create_manifest(root, output=None):
    supplied = Path(root).expanduser()
    if supplied.is_symlink():
        raise ValueError("root must not be a symlink")
    base = supplied.resolve(strict=True)
    if not base.is_dir():
        raise NotADirectoryError(str(base))
    excluded = Path(output).expanduser().resolve(strict=False) if output is not None else None
    records = []

    def walk_error(error):
        raise error

    for current, directories, filenames in os.walk(base, topdown=True, followlinks=False, onerror=walk_error):
        folder = Path(current)
        kept = []
        for name in sorted(directories):
            if name == ".git":
                continue
            candidate = folder / name
            try:
                linked = _is_link_or_junction(candidate)
            except FileNotFoundError:
                linked = True
            if not linked:
                kept.append(name)
        directories[:] = kept
        for name in sorted(filenames):
            candidate = folder / name
            try:
                if _is_link_or_junction(candidate) or not candidate.is_file():
                    continue
                if excluded is not None and candidate.resolve(strict=False) == excluded:
                    continue
                size, digest = _sha256(candidate)
            except OSError as exc:
                raise OSError(f"cannot read file {candidate.name}: {type(exc).__name__}") from exc
            records.append({"path": candidate.relative_to(base).as_posix(), "size": size, "sha256": digest})
    records.sort(key=lambda item: item["path"].casefold())
    return {"version": FORMAT_VERSION, "files": records}


def write_manifest(root, output):
    destination = Path(output).expanduser().absolute()
    document = create_manifest(root, destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(document, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    destination.write_text(payload, encoding="utf-8")
    return document


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON object key")
        result[key] = value
    return result


def _reject_constant(value):
    raise ValueError(f"invalid JSON constant: {value}")


def read_manifest(path):
    text = Path(path).read_text(encoding="utf-8-sig")
    try:
        return json.loads(text, object_pairs_hook=_unique_pairs, parse_constant=_reject_constant)
    except (json.JSONDecodeError, ValueError) as exc:
        raise ValueError("invalid manifest JSON") from exc


def _validated_records(document):
    if not isinstance(document, dict) or set(document) != {"version", "files"}:
        raise ValueError("invalid manifest structure")
    if type(document["version"]) is not int or document["version"] != FORMAT_VERSION or not isinstance(document["files"], list):
        raise ValueError("unsupported manifest version or file list")
    records = {}
    folded = set()
    for item in document["files"]:
        if not isinstance(item, dict) or set(item) != {"path", "size", "sha256"}:
            raise ValueError("invalid file record")
        rel = item["path"]
        if not isinstance(rel, str) or not rel or "\\" in rel:
            raise ValueError("invalid relative path")
        posix, windows = PurePosixPath(rel), PureWindowsPath(rel)
        parts = rel.split("/")
        if posix.is_absolute() or windows.is_absolute() or windows.drive or any(part in {"", ".", ".."} for part in parts):
            raise ValueError("invalid relative path")
        if rel.casefold() in folded:
            raise ValueError("duplicate path")
        folded.add(rel.casefold())
        if type(item["size"]) is not int or item["size"] < 0:
            raise ValueError("invalid file size")
        digest = item["sha256"]
        if not isinstance(digest, str) or len(digest) != 64 or any(char not in "0123456789abcdef" for char in digest):
            raise ValueError("invalid SHA-256 digest")
        records[rel] = item
    return records


def verify_manifest(root, manifest_path):
    document = read_manifest(manifest_path)
    return verify_document(root, document)


def verify_document(root, document):
    supplied = Path(root).expanduser()
    if supplied.is_symlink():
        raise ValueError("root must not be a symlink")
    base = supplied.resolve(strict=True)
    if not base.is_dir():
        raise NotADirectoryError(str(base))
    records = _validated_records(document)
    results = []
    for rel, item in records.items():
        path = base.joinpath(*rel.split("/"))
        cursor = base
        missing = False
        for component in rel.split("/"):
            cursor = cursor / component
            try:
                if _is_link_or_junction(cursor):
                    raise ValueError("manifest path traverses a symbolic link or junction")
            except FileNotFoundError:
                missing = True
                break
        if not path.resolve(strict=False).is_relative_to(base):
            raise ValueError("manifest path escapes root")
        if missing or not path.exists():
            results.append({"path": rel, "status": "missing"})
            continue
        if not path.is_file():
            raise ValueError("manifest path is not a regular file")
        size, digest = _sha256(path)
        status = "ok" if size == item["size"] and digest == item["sha256"] else "changed"
        results.append({"path": rel, "status": status})
    results.sort(key=lambda item: item["path"].casefold())
    summary = {status: sum(record["status"] == status for record in results) for status in ("ok", "changed", "missing")}
    return {"results": results, "summary": summary}
