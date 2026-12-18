"""Static pyproject.toml and source-import auditing."""
from __future__ import annotations

import ast
import os
from pathlib import Path
import re
import sys
import tomllib
from typing import Any

_SKIP_DIRS = {".git", ".venv", "build", "dist", "__pycache__"}
_TEST_DIRS = {"test", "tests"}
_REQUIRED = ("name", "version", "description", "requires-python")
_DYNAMIC_ALLOWED = {
    "version", "description", "readme", "requires-python", "license",
    "authors", "maintainers", "keywords", "classifiers", "urls",
    "scripts", "gui-scripts", "entry-points", "dependencies", "optional-dependencies",
}
_REQ_NAME = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)")
_NAME = re.compile(r"^[A-Za-z0-9]+(?:[._-][A-Za-z0-9]+)*$")
_PYTHON_SPEC = re.compile(r"^\s*(?:~=|==|!=|<=|>=|<|>|===)\s*\d")
_IMPORT_ALIASES = {
    "PIL": "pillow", "yaml": "pyyaml", "cv2": "opencv-python",
    "sklearn": "scikit-learn", "bs4": "beautifulsoup4",
    "dateutil": "python-dateutil", "attr": "attrs",
}
_STDLIB = getattr(sys, "stdlib_module_names", frozenset())


class AuditInputError(Exception):
    """An input file or directory could not be audited."""

    def __init__(self, code: str, project: str | None = None):
        super().__init__(code)
        self.code = code
        self.project = project


def _issue(code: str, field: str) -> dict[str, str]:
    return {"code": code, "field": field}


def _module_roots(project_root: Path) -> list[Path]:
    roots = [project_root]
    source = project_root / "src"
    if source.is_dir() and not source.is_symlink():
        roots.append(source)
    return roots


def _module_exists(project_root: Path, module: str) -> bool:
    parts = module.split(".")
    if not parts or any(not part.isidentifier() for part in parts):
        return False
    for source_root in _module_roots(project_root):
        base = source_root.joinpath(*parts)
        if base.with_suffix(".py").is_file():
            return True
        if (base / "__init__.py").is_file():
            return True
    return False


def _source_roots(project_root: Path) -> list[Path]:
    return _module_roots(project_root)


def _local_top_level_names(project_root: Path) -> set[str]:
    names: set[str] = set()
    for source_root in _source_roots(project_root):
        try:
            for child in source_root.iterdir():
                if child.name == "src" or child.name in _SKIP_DIRS or child.name in _TEST_DIRS:
                    continue
                if child.is_file() and child.suffix == ".py":
                    names.add(child.stem)
                elif child.is_dir() and not child.is_symlink():
                    names.add(child.name)
        except OSError as exc:
            raise AuditInputError("read_error") from exc
    return names


def _python_files(project_root: Path):
    files: list[Path] = []
    for source_root in _source_roots(project_root):
        def onerror(_error: OSError) -> None:
            raise AuditInputError("read_error")
        for current, dirs, names in os.walk(source_root, topdown=True, followlinks=False, onerror=onerror):
            current_path = Path(current)
            dirs[:] = sorted(name for name in dirs if name not in _SKIP_DIRS and name not in _TEST_DIRS and not (current_path / name).is_symlink())
            for name in sorted(names):
                candidate = current_path / name
                if candidate.suffix == ".py" and not candidate.is_symlink():
                    files.append(candidate)
    return sorted(set(files), key=lambda path: path.relative_to(project_root).as_posix().casefold())


def _declared_dependency_names(project: dict[str, Any], issues: list[dict[str, str]]) -> set[str]:
    declared: set[str] = set()
    for field in ("dependencies",):
        value = project.get(field, [])
        if not isinstance(value, list):
            issues.append(_issue("invalid_type", f"project.{field}"))
            continue
        for requirement in value:
            if not isinstance(requirement, str):
                issues.append(_issue("invalid_requirement", f"project.{field}"))
                continue
            match = _REQ_NAME.match(requirement)
            if match:
                declared.add(re.sub(r"[-_.]+", "-", match.group(1)).casefold())
            else:
                issues.append(_issue("invalid_requirement", f"project.{field}"))
    optional = project.get("optional-dependencies", {})
    if not isinstance(optional, dict):
        issues.append(_issue("invalid_type", "project.optional-dependencies"))
    else:
        for group, requirements in optional.items():
            if not isinstance(requirements, list):
                issues.append(_issue("invalid_type", "project.optional-dependencies"))
                continue
            for requirement in requirements:
                if not isinstance(requirement, str):
                    issues.append(_issue("invalid_requirement", "project.optional-dependencies"))
                    continue
                match = _REQ_NAME.match(requirement)
                if match:
                    declared.add(re.sub(r"[-_.]+", "-", match.group(1)).casefold())
                else:
                    issues.append(_issue("invalid_requirement", "project.optional-dependencies"))
    return declared


def _import_roots(project_root: Path, issues: list[dict[str, str]]) -> set[str]:
    imports: set[str] = set()
    try:
        files = _python_files(project_root)
        for source in files:
            relative = source.relative_to(project_root).as_posix()
            try:
                tree = ast.parse(source.read_text(encoding="utf-8-sig"), filename=relative)
            except (OSError, UnicodeError) as exc:
                raise AuditInputError("read_error") from exc
            except SyntaxError:
                issues.append(_issue("invalid_python", f"source.{relative}"))
                continue
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    imports.update(alias.name.split(".", 1)[0] for alias in node.names)
                elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                    imports.add(node.module.split(".", 1)[0])
    except OSError as exc:
        raise AuditInputError("read_error") from exc
    return imports


def _validate_project(project_root: Path, document: dict[str, Any]) -> list[dict[str, str]]:
    issues: list[dict[str, str]] = []
    project = document.get("project")
    if not isinstance(project, dict):
        return [_issue("missing_or_invalid_table", "project")]

    dynamic_value = project.get("dynamic", [])
    if not isinstance(dynamic_value, list) or any(not isinstance(item, str) for item in dynamic_value):
        issues.append(_issue("invalid_type", "project.dynamic"))
        dynamic: set[str] = set()
    else:
        dynamic = set(dynamic_value)
        for field in sorted(dynamic):
            if field == "name" or field not in _DYNAMIC_ALLOWED:
                issues.append(_issue("unsupported_dynamic_field", f"project.dynamic.{field}"))
            else:
                issues.append(_issue("dynamic_field", f"project.dynamic.{field}"))

    for field in _REQUIRED:
        value = project.get(field)
        if value is None:
            if field not in dynamic:
                issues.append(_issue("missing_field", f"project.{field}"))
            continue
        if not isinstance(value, str) or not value.strip():
            issues.append(_issue("invalid_value", f"project.{field}"))
        elif field == "name" and not _NAME.fullmatch(value):
            issues.append(_issue("invalid_value", "project.name"))
        elif field == "requires-python" and not all(_PYTHON_SPEC.match(part) for part in value.split(",")):
            issues.append(_issue("invalid_value", "project.requires-python"))

    default_readme = project_root / "README.md"
    if not default_readme.is_file():
        issues.append(_issue("missing_file", "README.md"))
    readme = project.get("readme")
    readme_path = None
    if isinstance(readme, str):
        readme_path = readme
    elif isinstance(readme, dict):
        if isinstance(readme.get("file"), str):
            readme_path = readme["file"]
        elif "text" not in readme:
            issues.append(_issue("invalid_value", "project.readme"))
    elif readme is not None:
        issues.append(_issue("invalid_type", "project.readme"))
    if readme_path:
        candidate = (project_root / readme_path).resolve(strict=False)
        if not candidate.is_relative_to(project_root.resolve()) or not candidate.is_file():
            issues.append(_issue("missing_file", "project.readme"))

    scripts = project.get("scripts", {})
    if not isinstance(scripts, dict):
        issues.append(_issue("invalid_type", "project.scripts"))
    else:
        for script_name, target in sorted(scripts.items(), key=lambda item: str(item[0])):
            field = f"project.scripts.{script_name}"
            if not isinstance(target, str) or target.count(":") != 1:
                issues.append(_issue("invalid_entry_point", field))
                continue
            module, object_path = target.split(":", 1)
            if not object_path or any(not part.isidentifier() for part in object_path.split(".")):
                issues.append(_issue("invalid_entry_point", field))
            if not _module_exists(project_root, module):
                issues.append(_issue("missing_script_module", field))

    if "dependencies" not in dynamic:
        declared = _declared_dependency_names(project, issues)
        local_names = _local_top_level_names(project_root)
        for imported in sorted(_import_roots(project_root, issues)):
            if imported in _STDLIB or imported in local_names or imported == "__future__":
                continue
            distribution = _IMPORT_ALIASES.get(imported, imported)
            normalized = re.sub(r"[-_.]+", "-", distribution).casefold()
            if normalized not in declared:
                issues.append(_issue("undeclared_runtime_dependency", f"project.dependencies.{imported}"))

    unique = {(item["code"], item["field"]): item for item in issues}
    return sorted(unique.values(), key=lambda item: (item["field"].casefold(), item["code"], item["field"]))


def audit_project(project_root: str | os.PathLike[str]) -> dict[str, Any]:
    """Audit one project directory and return value-free findings."""
    root = Path(project_root).expanduser()
    try:
        if root.is_symlink() or not root.is_dir():
            raise AuditInputError("invalid_root")
        resolved = root.resolve(strict=True)
        manifest = resolved / "pyproject.toml"
        if not manifest.is_file():
            return {"path": ".", "issues": [_issue("missing_file", "pyproject.toml")]}
        try:
            with manifest.open("rb") as stream:
                document = tomllib.load(stream)
        except tomllib.TOMLDecodeError as exc:
            raise AuditInputError("invalid_toml", ".") from exc
        except (OSError, UnicodeError) as exc:
            raise AuditInputError("read_error", ".") from exc
        if not isinstance(document, dict):
            return {"path": ".", "issues": [_issue("invalid_document", "pyproject.toml")]}
        return {"path": ".", "issues": _validate_project(resolved, document)}
    except AuditInputError:
        raise
    except OSError as exc:
        raise AuditInputError("read_error") from exc


def _discover_projects(root: Path) -> list[Path]:
    projects: list[Path] = []
    def onerror(_error: OSError) -> None:
        raise AuditInputError("read_error")
    for current, dirs, names in os.walk(root, topdown=True, followlinks=False, onerror=onerror):
        current_path = Path(current)
        dirs[:] = sorted(name for name in dirs if name not in _SKIP_DIRS and not (current_path / name).is_symlink())
        if "pyproject.toml" in names:
            projects.append(current_path)
    return sorted(projects, key=lambda path: path.relative_to(root).as_posix().casefold())


def audit_directory(directory: str | os.PathLike[str], recursive: bool = False) -> dict[str, Any]:
    """Audit a project directory, optionally searching nested projects."""
    supplied = Path(directory).expanduser()
    try:
        if supplied.is_symlink() or not supplied.is_dir():
            raise AuditInputError("invalid_root")
        root = supplied.resolve(strict=True)
        if recursive:
            projects = _discover_projects(root)
            if not projects:
                return {"projects": [{"path": ".", "issues": [_issue("missing_file", "pyproject.toml")] }]}
        else:
            projects = [root]
        reports = []
        for project_root in projects:
            try:
                report = audit_project(project_root)
            except AuditInputError as exc:
                relative = project_root.relative_to(root).as_posix() or "."
                raise AuditInputError(exc.code, relative) from exc
            report["path"] = project_root.relative_to(root).as_posix() or "."
            reports.append(report)
        reports.sort(key=lambda item: (item["path"].casefold(), item["path"]))
        findings = sum(len(item["issues"]) for item in reports)
        return {"projects": reports, "summary": {"projects": len(reports), "findings": findings}}
    except AuditInputError as exc:
        if exc.project is not None:
            try:
                relative = (root / exc.project).relative_to(root).as_posix()
            except (NameError, ValueError):
                relative = "."
            raise AuditInputError(exc.code, relative) from exc
        raise
    except OSError as exc:
        raise AuditInputError("read_error") from exc
