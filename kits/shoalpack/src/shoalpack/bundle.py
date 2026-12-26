"""Read ZIP members, never extract them. No directory scans or network services."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile
import unicodedata
from zipfile import BadZipFile, ZipFile, ZipInfo, ZIP_DEFLATED, ZIP_STORED
import zlib

from .presentation import front_matter

MIB = 2**20
MAX_ENTRY = 32 * MIB
MAX_CONTENT = 160 * MIB
MAX_ENTRIES = 20000
MAX_PROJECTS = 160
METADATA = ("README.md", "index.html", "MANIFEST.json", "SHA256SUMS")
RESERVED = re.compile(r"(?i)(con|prn|aux|nul|com[0-9¹²³]|lpt[0-9¹²³])(?:\..*)?")
COMMIT = re.compile(r"(?:[a-f0-9]{40}|[a-f0-9]{64})")
DIGEST = re.compile(r"[a-f0-9]{64}")


class BundleError(ValueError):
    """A file did not meet the collection contract."""


def require(condition, message):
    if not condition:
        raise BundleError(message)


def digest(blob: bytes) -> str:
    return sha256(blob).hexdigest()


def canonical(obj) -> bytes:
    return (json.dumps(obj, indent=2, ensure_ascii=False, sort_keys=True) + "\n").encode()


def valid_label(label):
    require(isinstance(label, str) and label.strip() == label and 1 <= len(label) <= 80, "Invalid title")
    require(all(c.isprintable() for c in label), "Invalid title")
    return label


def valid_name(name):
    require(isinstance(name, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", name), "Invalid project name")
    require(not RESERVED.fullmatch(name) and not name.endswith("."), "Reserved project name")
    return name


def member_path(item: ZipInfo):
    name = item.filename
    require(item.orig_filename == name and len(name) <= 220, "Invalid or long path")
    path = name.removesuffix("/")
    require(unicodedata.normalize("NFC", path) == path, "Use NFC names")
    require(not re.search(r'[\\<>:"|?*]', path), "Non-portable member path")
    for part in path.split("/"):
        require(part and not part.endswith((".", " ")) and part.isprintable(), "Unsafe path")
        require(len(part.encode()) <= 160 and not RESERVED.fullmatch(part), "Reserved or long component")
        require(part.casefold() not in {".git", ".env", "__pycache__", "node_modules", ".venv"}, "Private or generated folder")
    require(not (item.flag_bits & 1), "Encrypted members are unsupported")
    require(item.compress_type in {ZIP_DEFLATED, ZIP_STORED}, "Unsupported compression")
    require(item.file_size <= MAX_ENTRY, "Member is too large")
    mode = item.external_attr >> 16
    kind = stat.S_IFMT(mode)
    require(kind in {0, stat.S_IFDIR if item.is_dir() else stat.S_IFREG}, "Links and special files are unsupported")
    if item.is_dir():
        require(item.file_size == 0, "Directory with content")
    return path, bool(mode & 0o111)


@dataclass(frozen=True)
class Member:
    content: bytes
    runnable: bool = False


def read_zip(source: Path, *, limit=MAX_CONTENT):
    require(source.is_file() and source.stat().st_size <= MAX_CONTENT + 16*MIB, "Expected a bounded ZIP file")
    items = {}
    dirs = {}
    seen = set()
    total = 0
    try:
        with ZipFile(source) as z:
            require(0 < len(z.infolist()) <= MAX_ENTRIES + 5000, "Archive member count outside limit")
            for info in z.infolist():
                path, executable = member_path(info)
                key = path.casefold()
                require(key not in seen, "Repeated or case-colliding path")
                seen.add(key)
                parts = path.split("/")
                # A parent cannot be spelled two ways, nor can it be a file.
                for i in range(1, len(parts)+1):
                    component = "/".join(parts[:i])
                    pair = component, (i != len(parts) or info.is_dir())
                    require(dirs.setdefault(component.casefold(), pair) == pair, "Conflicting folders")
                total += info.file_size
                require(total <= limit, "Archive exceeds uncompressed size limit")
                if not info.is_dir():
                    items[path] = Member(z.read(info), executable)
            comment = z.comment
    except (BadZipFile, RuntimeError, EOFError, zlib.error, UnicodeError, NotImplementedError) as exc:
        raise BundleError("Unreadable ZIP or CRC mismatch") from exc
    return items, comment, total, len(seen)


def profile(source: Path, remaining=MAX_CONTENT):
    files, comment, total, _ = read_zip(source, limit=remaining)
    revision = comment.decode("ascii", "replace")
    require(COMMIT.fullmatch(revision), "Expected a Git archive ZIP comment with a full commit ID")
    roots = {k.split("/")[0] for k in files}
    require(len(roots) == 1, "Every input must contain one project directory")
    name = valid_name(roots.pop())
    for required in ("README.md", "LICENSE"):
        require(name + "/" + required in files and files[name + "/" + required].content.strip(),
                f"{name}: missing {required}")
    data = {
        "name": name, "commit": revision, "bytes": total, "files": len(files),
        "chinese": name + "/README.zh-CN.md" in files,
        "ci": any(k.startswith(name + "/.github/workflows/") and k.endswith((".yml", ".yaml")) for k in files),
    }
    return data, files


def compose(projects, files, title):
    manifest = {
        "format": "shoalpack", "version": 1, "label": valid_label(title),
        "projects": sorted(projects, key=lambda p: p["name"].casefold()),
        "members": {k: {"bytes": len(v.content), "sha256": digest(v.content), "executable": v.runnable}
                    for k, v in sorted(files.items())},
    }
    result = dict(files)
    md, page = front_matter(manifest)
    result["README.md"] = Member(md.encode())
    result["index.html"] = Member(page.encode())
    result["MANIFEST.json"] = Member(canonical(manifest))
    records = "".join(f"{digest(m.content)}  {path}\n" for path, m in sorted(result.items()))
    result["SHA256SUMS"] = Member(records.encode())
    require(len(result) <= MAX_ENTRIES and sum(len(f.content) for f in result.values()) <= MAX_CONTENT, "Collection too large")
    return result


def store(path, files):
    # Fixed order, fixed timestamp, and no source filesystem metadata.
    with ZipFile(path, "w", compression=ZIP_DEFLATED, compresslevel=7, allowZip64=False) as z:
        for name, member in sorted(files.items()):
            entry = ZipInfo(name, (2000, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = (0o100755 if member.runnable else 0o100644) << 16
            z.writestr(entry, member.content, compress_type=ZIP_DEFLATED, compresslevel=7)


def publish(target, produce):
    """Keep partial results private and never replace an existing file."""
    dest = Path(target).absolute()
    require(dest.suffix.lower() == ".zip", "Output must end in .zip")
    require(not os.path.lexists(dest), "Output already exists")
    with tempfile.TemporaryDirectory(prefix=".shoal-", dir=dest.parent) as temp:
        stage = Path(temp) / "result.zip"
        result = produce(stage)
        # A hard link is atomic and fails if the destination was taken meanwhile.
        try:
            os.link(stage, dest)
        except OSError as exc:
            raise BundleError("Cannot publish a new file; use an empty destination on a hard-link capable volume") from exc
    return result


def build(sources, output, title="Source collection"):
    inputs = [Path(f) for f in sources]
    require(1 <= len(inputs) <= MAX_PROJECTS, "Provide 1–160 Git archives")
    valid_label(title)
    projects, payload, seen = [], {}, set()
    total = 0
    for source in inputs:
        project, files = profile(source, MAX_CONTENT - total)
        key = project["name"].casefold()
        require(key not in seen, "Duplicate project name")
        seen.add(key)
        projects.append(project)
        for path, member in files.items():
            name = "sources/" + path
            require(len(name) <= 220, "Collection path too long")
            payload[name] = member
        total += project["bytes"]
        require(len(payload) + len(METADATA) <= MAX_ENTRIES, "Too many source files")
    package = compose(projects, payload, title)

    def produce(stage):
        store(stage, package)
        return verify(stage)

    return publish(output, produce)


def snapshot(repo, output, name):
    """Export the committed HEAD of one explicitly supplied local repository."""
    repo = Path(repo).resolve(strict=True)
    valid_name(name)
    require(repo.is_dir(), "Expected a Git worktree")
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_TERMINAL_PROMPT="0", GIT_NO_LAZY_FETCH="1", GIT_OPTIONAL_LOCKS="0")

    def git(*args):
        try:
            p = subprocess.run(["git", "-C", str(repo), *args], env=env, timeout=90,
                               capture_output=True, check=True)
        except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
            raise BundleError("Git failed; provide a trusted local checkout with HEAD and all objects available") from exc
        return p.stdout.decode("utf-8", "strict").rstrip("\r\n")

    require(Path(git("rev-parse", "--show-toplevel")).resolve() == repo, "Select the repository root")
    head = git("rev-parse", "--verify", "HEAD^{commit}")
    require(COMMIT.fullmatch(head), "Invalid HEAD")
    require("commit" not in git("ls-tree", "-r", "--format=%(objecttype)", head).splitlines(),
            "Submodules are not included; use independent project snapshots")

    def produce(stage):
        git("archive", "--format=zip", "--prefix=" + name + "/", "-o", str(stage), head)
        project, _ = profile(stage)
        require(project["commit"] == head, "Snapshot revision mismatch")
        return project

    return publish(output, produce)


def verify(source, expected=None):
    path = Path(source)
    require(path.is_file() and path.stat().st_size <= MAX_CONTENT + 16*MIB, "Expected a bounded collection")
    with path.open("rb") as stream:
        from hashlib import file_digest
        archive_sha = file_digest(stream, "sha256").hexdigest()
    if expected is not None:
        require(isinstance(expected, str) and DIGEST.fullmatch(expected.lower()) and archive_sha == expected.lower(),
                "Collection checksum mismatch")
    data, comment, _, count = read_zip(path)
    require(count == len(data) and not comment and set(METADATA).issubset(data), "Invalid collection layout")
    try:
        spec = json.loads(data["MANIFEST.json"].content.decode())
    except (ValueError, RecursionError) as exc:
        raise BundleError("Invalid manifest") from exc
    require(isinstance(spec, dict) and spec.get("format") == "shoalpack" and spec.get("version") == 1, "Wrong collection format")
    projects = spec.get("projects")
    require(isinstance(projects, list) and 1 <= len(projects) <= MAX_PROJECTS, "Missing projects")
    files = {k: v for k, v in data.items() if k not in METADATA}
    groups = {}
    for key, obj in files.items():
        parts = key.split("/", 2)
        require(len(parts) == 3 and parts[0] == "sources", "Unexpected file")
        groups.setdefault(parts[1], {})[parts[2]] = obj
    checked = []
    for original in projects:
        require(isinstance(original, dict), "Invalid project metadata")
        name = valid_name(original.get("name"))
        commit = original.get("commit")
        require(isinstance(commit, str) and COMMIT.fullmatch(commit), "Invalid revision ID")
        require(name in groups, "Missing or duplicated project")
        members = groups.pop(name)
        require(all(k in members and members[k].content.strip() for k in ("README.md", "LICENSE")), "Missing documentation")
        checked.append({
            "name": name, "commit": commit, "files": len(members),
            "bytes": sum(len(v.content) for v in members.values()),
            "chinese": "README.zh-CN.md" in members,
            "ci": any(k.startswith(".github/workflows/") and k.endswith((".yml", ".yaml")) for k in members),
        })
    require(not groups, "Unlisted project")
    rebuilt = compose(checked, files, spec.get("label"))
    for key in METADATA:
        require(data[key] == rebuilt[key], "Content mismatch: " + key)
    return {"label": spec["label"], "projects": checked, "source_files": len(files),
            "source_bytes": sum(len(m.content) for m in files.values()), "sha256": archive_sha}


def compare(before, after):
    """Compare verified file identities, not working directories."""
    def index(archive):
        verified = verify(archive)
        with ZipFile(archive) as z:
            metadata = json.loads(z.read("MANIFEST.json"))
        return {p["name"]: p["commit"] for p in verified["projects"]}, metadata["members"]
    old, a = index(before)
    new, b = index(after)
    return {
        "added": sorted(new.keys() - old.keys()),
        "removed": sorted(old.keys() - new.keys()),
        "revised": sorted(k for k in old.keys() & new.keys() if old[k] != new[k]),
        "files_added": sorted(b.keys() - a.keys()),
        "files_removed": sorted(a.keys() - b.keys()),
        "files_changed": sorted(k for k in a.keys() & b.keys() if a[k] != b[k]),
    }
