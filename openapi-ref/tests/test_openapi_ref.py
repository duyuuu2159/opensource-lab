"""Unit and CLI tests for openapi_ref (standard library only)."""
from __future__ import annotations

import contextlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from openapi_ref import InputError, check_document, check_text, main, resolve_local_reference


def document(**overrides):
    base = {
        "openapi": "3.1.0",
        "info": {"title": "Demo API", "version": "1.0.0"},
        "paths": {},
    }
    base.update(overrides)
    return base


def valid_operation(**overrides):
    operation = {"responses": {"200": {"description": "ok"}}}
    operation.update(overrides)
    return operation


def codes(report):
    return [entry["code"] for entry in report["findings"]]


class ReferenceResolutionTests(unittest.TestCase):
    def test_clean_document_with_valid_refs(self):
        doc = document(
            schema={"type": "object"},
            components={"schemas": {"User": {"type": "object", "properties": {"name": {"type": "string"}}}}},
            paths={
                "/users": {
                    "get": valid_operation(
                        responses={"200": {"description": "ok", "content": {"application/json": {"schema": {"$ref": "#/components/schemas/User"}}}}}
                    )
                }
            },
        )
        report = check_document(doc)
        self.assertEqual(report["findings"], [])
        self.assertEqual(report["summary"], {"total": 0, "errors": 0, "warnings": 0})
        self.assertEqual(report["refs_total"], 1)
        self.assertEqual(report["refs_local_resolved"], 1)

    def test_broken_local_ref_has_path_and_detail(self):
        doc = document(components={"schemas": {"User": {"$ref": "#/components/schemas/Missing"}}})
        report = check_document(doc)
        self.assertEqual(report["refs_total"], 1)
        self.assertEqual(report["refs_local_resolved"], 0)
        broken = [entry for entry in report["findings"] if entry["code"] == "broken_ref"]
        self.assertEqual(len(broken), 1)
        self.assertEqual(broken[0]["severity"], "error")
        self.assertEqual(broken[0]["path"], "/components/schemas/User/$ref")
        self.assertIn("#/components/schemas/Missing", broken[0]["detail"])
        self.assertEqual(report["summary"]["errors"], 1)

    def test_pointer_escape_slash_and_tilde(self):
        doc = {
            "openapi": "3.0.3",
            "info": {"title": "T", "version": "1"},
            "paths": {},
            "components": {
                "schemas": {
                    "a/b~c": {"type": "string"},
                    "plain": {"$ref": "#/components/schemas/a~1b~0c"},
                },
                "parameters": {"weird~name": {"name": "id", "in": "path", "required": True}},
            },
        }
        doc["paths"]["/x/{id}"] = {"get": valid_operation(parameters=[{"$ref": "#/components/parameters/weird~0name"}])}
        report = check_document(doc)
        self.assertEqual(report["findings"], [])
        self.assertEqual(report["refs_total"], 2)
        self.assertEqual(report["refs_local_resolved"], 2)
        self.assertTrue(resolve_local_reference(doc, "#/components/schemas/a~1b~0c")[0])

    def test_invalid_tilde_escape_is_broken(self):
        ref, target = resolve_local_reference({"a~b": 1}, "#/a~2b")
        self.assertFalse(ref)
        self.assertIsNone(target)
        for ref in ("#/a~", "#/a~x", "#/missing", "#not-a-pointer"):
            with self.subTest(ref=ref):
                found, _ = resolve_local_reference({"a": 1}, ref)
                self.assertFalse(found)

    def test_array_indexes_in_pointer_and_out_of_range(self):
        doc = {"items": [{"value": 1}, {"value": 2}]}
        self.assertTrue(resolve_local_reference(doc, "#/items/0/value")[0])
        for ref in ("#/items/2", "#/items/01", "#/items/-1", "#/items/-1/value", "#/items/0/missing"):
            with self.subTest(ref=ref):
                self.assertFalse(resolve_local_reference(doc, ref)[0])

    def test_self_and_mutually_recursive_refs_do_not_recurse(self):
        doc = document(components={"schemas": {
            "Node": {"type": "object", "properties": {"next": {"$ref": "#/components/schemas/Node"}}},
            "A": {"properties": {"b": {"$ref": "#/components/schemas/B"}}},
            "B": {"properties": {"a": {"$ref": "#/components/schemas/A"}}},
        }})
        report = check_document(doc)
        self.assertEqual(report["findings"], [])
        self.assertEqual(report["refs_total"], 3)
        self.assertEqual(report["refs_local_resolved"], 3)

    def test_external_refs_are_warnings_and_not_followed(self):
        doc = document(components={"schemas": {
            "A": {"$ref": "#/components/schemas/B"},
            "B": {"type": "string"},
            "Remote": {"$ref": "https://example.invalid/schema.json"},
            "File": {"$ref": "./other.json#/definitions/X"},
        }})
        report = check_document(doc)
        self.assertEqual(report["refs_total"], 3)
        self.assertEqual(report["refs_local_resolved"], 1)
        warnings = [entry for entry in report["findings"] if entry["code"] == "external_ref_not_checked"]
        self.assertEqual(len(warnings), 2)
        self.assertTrue(all(entry["severity"] == "warning" for entry in warnings))
        self.assertEqual(report["summary"], {"total": 2, "errors": 0, "warnings": 2})
        self.assertEqual({entry["path"] for entry in warnings}, {"/components/schemas/Remote/$ref", "/components/schemas/File/$ref"})

    def test_invalid_non_string_or_empty_ref(self):
        doc = document(components={"schemas": {"A": {"$ref": 5}, "B": {"$ref": ""}}})
        report = check_document(doc)
        invalid = [entry for entry in report["findings"] if entry["code"] == "invalid_ref"]
        self.assertEqual(len(invalid), 2)
        self.assertEqual(report["refs_total"], 2)
        self.assertEqual(report["refs_local_resolved"], 0)

    def test_root_fragment_resolves_to_whole_document(self):
        doc = document()
        found, target = resolve_local_reference(doc, "#")
        self.assertTrue(found)
        self.assertIs(target, doc)
        report = check_document(document(components={"schemas": {"Any": {"$ref": "#"}}}))
        self.assertEqual(report["findings"], [])
        self.assertEqual(report["refs_local_resolved"], 1)

    def test_summary_counts_and_sorted_deterministic_findings(self):
        doc = document(components={"schemas": {"Z": {"$ref": "#/missing"}, "A": {"$ref": "https://example.invalid/a"}}})
        first = check_document(doc)
        second = check_document(doc)
        self.assertEqual(first, second)
        self.assertEqual(first["summary"], {"total": 2, "errors": 1, "warnings": 1})
        self.assertEqual([entry["path"] for entry in first["findings"]], ["/components/schemas/A/$ref", "/components/schemas/Z/$ref"])


class StructureAndOperationTests(unittest.TestCase):
    def test_duplicate_operation_ids_reported_at_every_occurrence(self):
        doc = document(paths={
            "/a": {"get": valid_operation(operationId="same")},
            "/b": {"post": valid_operation(operationId="same")},
            "/c": {"get": valid_operation(operationId="unique")},
        })
        report = check_document(doc)
        dupes = [entry for entry in report["findings"] if entry["code"] == "duplicate_operation_id"]
        self.assertEqual([entry["path"] for entry in dupes], ["/paths/~1a/get", "/paths/~1b/post"])
        self.assertEqual(len(dupes), 2)

    def test_missing_or_empty_or_invalid_responses(self):
        doc = document(paths={"/a": {"get": {"operationId": "x"}, "post": {"responses": {}}, "put": {"responses": []}, "patch": valid_operation()}})
        report = check_document(doc)
        missing = [entry for entry in report["findings"] if entry["code"] == "missing_responses"]
        self.assertEqual([entry["path"] for entry in missing], ["/paths/~1a/get", "/paths/~1a/post", "/paths/~1a/put"])

    def test_path_placeholder_rules(self):
        doc = document(paths={"/users/{userId}/posts/{postId}": {"get": valid_operation(parameters=[
            {"name": "userId", "in": "path", "required": True},
            {"name": "extra", "in": "path", "required": True},
            {"name": "postId", "in": "query", "required": False},
        ])}})
        report = check_document(doc)
        missing = [entry for entry in report["findings"] if entry["code"] == "missing_path_parameter"]
        unused = [entry for entry in report["findings"] if entry["code"] == "unused_path_parameter"]
        self.assertEqual(len(missing), 1)
        self.assertIn("postId", missing[0]["detail"])
        self.assertEqual(len(unused), 1)
        self.assertIn("extra", unused[0]["detail"])
        self.assertEqual(report["summary"]["errors"], 1)
        self.assertEqual(report["summary"]["warnings"], 1)

    def test_path_parameter_must_be_required(self):
        doc = document(paths={"/things/{id}": {"get": valid_operation(parameters=[{"name": "id", "in": "path"}])}})
        report = check_document(doc)
        self.assertEqual(codes(report), ["path_parameter_not_required"])
        self.assertEqual(report["findings"][0]["severity"], "warning")

    def test_path_item_parameters_apply_to_operations_and_can_be_referenced(self):
        doc = document(components={"parameters": {"Id": {"name": "id", "in": "path", "required": True}}}, paths={"/items/{id}": {"parameters": [{"$ref": "#/components/parameters/Id"}], "get": valid_operation(), "delete": valid_operation()}})
        report = check_document(doc)
        self.assertEqual(report["findings"], [])
        self.assertEqual(report["refs_total"], 1)
        self.assertEqual(report["refs_local_resolved"], 1)

    def test_operation_parameter_overrides_path_item_parameter(self):
        doc = document(paths={"/items/{id}": {"parameters": [{"name": "id", "in": "path"}], "get": valid_operation(parameters=[{"name": "id", "in": "path", "required": True}])}})
        report = check_document(doc)
        self.assertEqual(report["findings"], [])

    def test_missing_info_title_version_and_bad_paths(self):
        for doc, expected_codes in [
            ({"openapi": "3.0.3", "info": {}, "paths": {}}, {"missing_info_title", "missing_info_version"}),
            ({"openapi": "3.0.1", "info": {"title": "x", "version": ""}, "paths": []}, {"missing_info_version", "invalid_paths"}),
            ({"openapi": "3.0.1", "paths": {}}, {"missing_info_title", "missing_info_version"}),
            ({"openapi": "2.0", "info": {"title": "x", "version": "1"}, "paths": {}}, {"missing_or_invalid_openapi_version"}),
            ({"info": {"title": "x", "version": "1"}, "paths": {}}, {"missing_or_invalid_openapi_version"}),
            ([], {"invalid_root"}),
        ]:
            with self.subTest(expected=expected_codes):
                report = check_document(doc)
                self.assertTrue(set(expected_codes).issubset(set(codes(report))), report)

    def test_non_http_mapping_keys_are_not_treated_as_operations(self):
        doc = document(paths={"/a": {"summary": "not an operation", "parameters": [], "x-extension": {"operationId": "bad"}}})
        report = check_document(doc)
        self.assertEqual(report["findings"], [])

    def test_unresolved_parameter_ref_does_not_cascade_placeholder_errors(self):
        doc = document(paths={"/a/{id}": {"get": valid_operation(parameters=[{"$ref": "#/components/parameters/Missing"}])}})
        report = check_document(doc)
        self.assertEqual(codes(report), ["broken_ref"])


class CliAndInputTests(unittest.TestCase):
    def run_main(self, argv, stdin_bytes=None, stdin_text=None):
        stdout, stderr = io.StringIO(), io.StringIO()
        if stdin_bytes is not None:
            stdin = type("FakeStdin", (), {"buffer": io.BytesIO(stdin_bytes)})()
        else:
            stdin = io.StringIO(stdin_text or "")
        with mock.patch("sys.stdin", stdin), contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = main(argv)
        return code, stdout.getvalue(), stderr.getvalue()

    def test_check_text_bom_and_invalid_json_errors(self):
        report = check_text("\ufeff" + json.dumps(document()))
        self.assertEqual(report["findings"], [])
        for bad in ("", "{", "[] trailing", '{"a":1,"a":2}', '{"a":NaN}', '{"a":Infinity}'):
            with self.subTest(bad=bad), self.assertRaises(InputError):
                check_text(bad)

    def test_cli_clean_and_findings_exit_codes_from_stdin(self):
        clean = json.dumps(document()).encode()
        code, out, err = self.run_main(["-"], stdin_bytes=clean)
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(json.loads(out)["summary"]["total"], 0)
        dirty = json.dumps(document(paths={"/a": {"get": {}}})).encode()
        code, out, err = self.run_main([], stdin_bytes=dirty)
        self.assertEqual(code, 1)
        self.assertEqual(err, "")
        report = json.loads(out)
        self.assertIn("missing_responses", codes(report))

    def test_cli_reads_json_file_and_does_not_modify_it(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "api.json"
            original = json.dumps(document(paths={"/x": {"get": valid_operation()}}), ensure_ascii=False).encode("utf-8")
            path.write_bytes(original)
            before = path.stat()
            code, out, err = self.run_main([str(path)])
            after = path.stat()
            self.assertEqual((code, err), (0, ""))
            self.assertEqual(path.read_bytes(), original)
            self.assertEqual((after.st_size, after.st_mtime_ns), (before.st_size, before.st_mtime_ns))
            self.assertEqual(json.loads(out)["refs_total"], 0)

    def test_cli_missing_file_and_bad_utf8_exit_two(self):
        with tempfile.TemporaryDirectory() as temp:
            missing = os.path.join(temp, "missing-api.json")
            code, out, err = self.run_main([missing])
            self.assertEqual((code, out), (2, ""))
            self.assertIn("error", json.loads(err))
            bad = Path(temp) / "bad.json"
            bad.write_bytes(b"\xff\xfe secret-marker")
            code, out, err = self.run_main([str(bad)])
            self.assertEqual((code, out), (2, ""))
            self.assertNotIn("secret-marker", err)
            self.assertNotIn("secret-marker", out)

    def test_cli_invalid_json_stdin_exit_two_without_stdout_or_echo(self):
        secret = b'{"secret": "TOPSECRET", "bad": NaN}'
        code, out, err = self.run_main([], stdin_bytes=secret)
        self.assertEqual((code, out), (2, ""))
        self.assertNotIn("TOPSECRET", err)
        self.assertEqual(json.loads(err), {"error": "invalid JSON input"})

    def test_cli_invalid_utf8_stdin_exit_two(self):
        code, out, err = self.run_main(["-"], stdin_bytes=b"\xff\xfe")
        self.assertEqual((code, out), (2, ""))
        self.assertIn("error", json.loads(err))

    def test_cli_invalid_usage_exits_two(self):
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as caught:
                main(["--no-such-option"])
        self.assertEqual(caught.exception.code, 2)

    def test_cli_external_ref_is_warning_exit_one(self):
        doc = document(components={"schemas": {"Remote": {"$ref": "https://example.invalid/schema.json"}}})
        code, out, err = self.run_main([], stdin_text=json.dumps(doc))
        self.assertEqual((code, err), (1, ""))
        report = json.loads(out)
        self.assertEqual(report["summary"], {"total": 1, "errors": 0, "warnings": 1})
        self.assertEqual(codes(report), ["external_ref_not_checked"])

    def test_cli_duplicate_json_keys_exit_two(self):
        code, out, err = self.run_main([], stdin_text='{"openapi":"3.0.1","openapi":"3.0.1"}')
        self.assertEqual((code, out), (2, ""))
        self.assertEqual(json.loads(err), {"error": "duplicate JSON object key"})


if __name__ == "__main__":
    unittest.main()
