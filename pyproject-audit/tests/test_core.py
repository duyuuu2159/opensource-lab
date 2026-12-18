from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from pyproject_audit.core import AuditInputError, audit_directory, audit_project

PROJECT = Path(__file__).resolve().parents[1]


def make_project(root: Path, *, dependencies=None, scripts=None, dynamic=None, readme=True, module=True):
    root.mkdir(parents=True, exist_ok=True)
    if readme:
        (root / "README.md").write_text("# sample\n", encoding="utf-8")
    if module:
        package = root / "sample_app"
        package.mkdir(exist_ok=True)
        (package / "__init__.py").write_text("def main(): return 0\n", encoding="utf-8")
    fields = ["name = 'sample-app'", "version = '1.2.3'", "description = 'Example project'", "requires-python = '>=3.11'"]
    if readme:
        fields.append("readme = 'README.md'")
    if scripts is not None:
        script_lines = [f"{name!r} = {target!r}" for name, target in scripts.items()]
    else:
        script_lines = ["sample = 'sample_app:main'"]
    if dependencies is not None:
        dep_lines = [repr(item) for item in dependencies]
    else:
        dep_lines = []
    if dynamic is not None:
        fields.append("dynamic = [" + ", ".join(repr(item) for item in dynamic) + "]")
    text = "[project]\n" + "\n".join(fields) + "\n"
    text += "dependencies = [" + ", ".join(dep_lines) + "]\n"
    text += "\n[project.scripts]\n" + "\n".join(script_lines) + "\n"
    (root / "pyproject.toml").write_text(text, encoding="utf-8")
    return root


class PyprojectAuditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_valid_project_has_no_findings(self):
        project = make_project(self.root / "valid")
        self.assertEqual(audit_project(project)["issues"], [])

    def test_missing_project_file_is_a_finding(self):
        self.root.mkdir(exist_ok=True)
        report = audit_project(self.root)
        self.assertEqual(report["issues"], [{"code": "missing_file", "field": "pyproject.toml"}])

    def test_missing_required_metadata_fields_are_reported(self):
        (self.root / "README.md").write_text("# x", encoding="utf-8")
        (self.root / "pyproject.toml").write_text("[project]\n", encoding="utf-8")
        fields = {item["field"] for item in audit_project(self.root)["issues"]}
        self.assertTrue({"project.name", "project.version", "project.description", "project.requires-python"}.issubset(fields))

    def test_missing_readme_file_is_reported(self):
        project = make_project(self.root / "no-readme", readme=False)
        fields = [item["field"] for item in audit_project(project)["issues"]]
        self.assertIn("README.md", fields)

    def test_missing_console_script_module_is_reported(self):
        project = make_project(self.root / "bad-entry", scripts={"sample": "missing_module:main"})
        issues = audit_project(project)["issues"]
        self.assertIn({"code": "missing_script_module", "field": "project.scripts.sample"}, issues)

    def test_dynamic_fields_are_reported_without_values(self):
        project = make_project(self.root / "dynamic", dynamic=["version"])
        issues = audit_project(project)["issues"]
        self.assertIn({"code": "dynamic_field", "field": "project.dynamic.version"}, issues)

    def test_undeclared_import_is_reported_by_module_name(self):
        project = make_project(self.root / "deps")
        (project / "sample_app" / "__init__.py").write_text("import requests\n", encoding="utf-8")
        issues = audit_project(project)["issues"]
        self.assertIn({"code": "undeclared_runtime_dependency", "field": "project.dependencies.requests"}, issues)

    def test_declared_import_is_accepted(self):
        project = make_project(self.root / "deps-ok", dependencies=["requests>=2"])
        (project / "sample_app" / "__init__.py").write_text("import requests\n", encoding="utf-8")
        self.assertNotIn("undeclared_runtime_dependency", {item["code"] for item in audit_project(project)["issues"]})

    def test_stdlib_import_is_not_external_dependency(self):
        project = make_project(self.root / "stdlib")
        (project / "sample_app" / "__init__.py").write_text("import json, pathlib\n", encoding="utf-8")
        self.assertEqual(audit_project(project)["issues"], [])

    def test_invalid_toml_is_exit_two_and_does_not_echo_values(self):
        project = self.root / "invalid"
        project.mkdir()
        (project / "pyproject.toml").write_text("SECRET = [\nprivate-value", encoding="utf-8")
        result = subprocess.run([sys.executable, "-B", "-m", "pyproject_audit", str(project)], cwd=PROJECT, text=True, capture_output=True)
        self.assertEqual(result.returncode, 2)
        self.assertNotIn("private-value", result.stdout + result.stderr)
        self.assertEqual(json.loads(result.stdout)["error"], "invalid_toml")

    def test_recursive_scan_skips_excluded_directories(self):
        make_project(self.root / "nested" / "good")
        make_project(self.root / ".venv" / "ignored")
        make_project(self.root / "build" / "ignored")
        report = audit_directory(self.root, recursive=True)
        self.assertEqual([item["path"] for item in report["projects"]], ["nested/good"])

    def test_recursive_scan_finds_multiple_projects_deterministically(self):
        make_project(self.root / "zeta")
        make_project(self.root / "alpha")
        report = audit_directory(self.root, recursive=True)
        self.assertEqual([item["path"] for item in report["projects"]], ["alpha", "zeta"])

    def test_cli_exit_zero_and_json_output(self):
        project = make_project(self.root / "ok-cli")
        result = subprocess.run([sys.executable, "-B", "-m", "pyproject_audit", str(project)], cwd=PROJECT, text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["summary"]["findings"], 0)

    def test_cli_findings_exit_one(self):
        project = self.root / "finding-cli"
        project.mkdir()
        (project / "pyproject.toml").write_text("[project]\nname='x'\n", encoding="utf-8")
        result = subprocess.run([sys.executable, "-B", "-m", "pyproject_audit", str(project)], cwd=PROJECT, text=True, capture_output=True)
        self.assertEqual(result.returncode, 1)
        self.assertTrue(json.loads(result.stdout)["projects"][0]["issues"])

    def test_cli_invalid_directory_exit_two(self):
        result = subprocess.run([sys.executable, "-B", "-m", "pyproject_audit", str(self.root / "absent")], cwd=PROJECT, text=True, capture_output=True)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(json.loads(result.stdout)["error"], "invalid_root")

    def test_user_metadata_values_are_never_output(self):
        project = make_project(self.root / "private")
        text = (project / "pyproject.toml").read_text(encoding="utf-8").replace("Example project", "PRIVATE-METADATA-VALUE")
        (project / "pyproject.toml").write_text(text, encoding="utf-8")
        result = subprocess.run([sys.executable, "-B", "-m", "pyproject_audit", str(project)], cwd=PROJECT, text=True, capture_output=True)
        self.assertNotIn("PRIVATE-METADATA-VALUE", result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
