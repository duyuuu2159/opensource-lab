"""Unit and CLI tests for glyphguard."""
from __future__ import annotations

import contextlib
import io
import json
import socket
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from glyphguard import audit_domain, audit_url, decode_punycode_label, scan_text
from glyphguard.core import InputError, main, validate_domain, validate_url


def run_cli(*args: str, stdin: object | None = None):
    """Invoke main in-process, returning status, stdout text, and stderr text."""
    stdout = io.StringIO()
    stderr = io.StringIO()
    status = main(list(args), stdin=io.StringIO("") if stdin is None else stdin, stdout=stdout, stderr=stderr)
    return status, stdout.getvalue(), stderr.getvalue()


class TextDetectionTests(unittest.TestCase):
    def test_01_clean_english_has_no_findings(self) -> None:
        report = scan_text("Hello, brave new world!")
        self.assertEqual(report["findings"], [])
        self.assertFalse(report["summary"]["suspicious"])
        self.assertEqual(report["summary"]["findings"], 0)
        self.assertEqual(set(report["summary"]["by_code"].values()), {0})

    def test_02_clean_chinese_and_latin_mix_has_no_findings(self) -> None:
        report = scan_text("你好,世界。这是使用 Python 编程的测试。")
        self.assertEqual(report["findings"], [])

    def test_03_cyrillic_lowercase_inventory_and_mixed_token(self) -> None:
        report = scan_text("p\u0430ypal")
        homoglyphs = [f for f in report["findings"] if f["code"] == "homoglyph"]
        self.assertEqual(len(homoglyphs), 1)
        self.assertEqual(homoglyphs[0]["token"], "\u0430")
        self.assertEqual(homoglyphs[0]["codepoint"], "U+0430")
        self.assertEqual(homoglyphs[0]["offset"], 1)
        self.assertEqual(homoglyphs[0]["column"], 2)
        mixed = [f for f in report["findings"] if f["code"] == "mixed_script"]
        self.assertEqual(len(mixed), 1)
        self.assertEqual(mixed[0]["token"], "p\u0430ypal")
        self.assertEqual(mixed[0]["offset"], 0)
        self.assertEqual(mixed[0]["codepoint"], "U+0430")
        sample = scan_text("\u0430\u0435\u043e\u0440\u0441\u0443\u0445\u0456\u0458")
        mapped = [f["explanation"] for f in sample["findings"] if f["code"] == "homoglyph"]
        self.assertEqual(len(mapped), 9)
        self.assertTrue(any("Latin 'a'" in item for item in mapped))
        self.assertTrue(any("Latin 'j'" in item for item in mapped))

    def test_04_cyrillic_uppercase_inventory(self) -> None:
        token = "\u0410\u0412\u0415\u041a\u041c\u041d\u041e\u0420\u0421\u0422\u0425"
        homoglyphs = [f for f in scan_text(token)["findings"] if f["code"] == "homoglyph"]
        self.assertEqual([f["codepoint"] for f in homoglyphs], [
            "U+0410", "U+0412", "U+0415", "U+041A", "U+041C", "U+041D",
            "U+041E", "U+0420", "U+0421", "U+0422", "U+0425",
        ])
        self.assertEqual([f["codepoint"] for f in homoglyphs if "Latin 'P'" in f["explanation"]], ["U+0420"])

    def test_05_greek_lowercase_inventory(self) -> None:
        token = "\u03b1\u03b5\u03b9\u03ba\u03bd\u03bf\u03c1\u03c4\u03c5\u03c7"
        homoglyphs = [f for f in scan_text(token)["findings"] if f["code"] == "homoglyph"]
        self.assertEqual(len(homoglyphs), 10)
        self.assertEqual(homoglyphs[0]["codepoint"], "U+03B1")
        self.assertIn("Greek character", homoglyphs[0]["explanation"])
        self.assertIn("Latin 'v'", homoglyphs[4]["explanation"])

    def test_06_greek_mixed_script_word(self) -> None:
        report = scan_text("l\u03bfgin")
        mixed = [f for f in report["findings"] if f["code"] == "mixed_script"]
        self.assertEqual(len(mixed), 1)
        self.assertEqual(mixed[0]["token"], "l\u03bfgin")
        self.assertEqual(mixed[0]["codepoint"], "U+03BF")
        self.assertEqual(mixed[0]["line"], 1)
        self.assertEqual(mixed[0]["column"], 1)
        self.assertIn("Latin 'o'", next(f for f in report["findings"] if f["code"] == "homoglyph")["explanation"])

    def test_07_greek_uppercase_inventory(self) -> None:
        token = "\u0391\u0392\u0395\u0397\u0399\u039a\u039c\u039d\u039f\u03a1\u03a4\u03a5\u03a7"
        report = scan_text(token)
        self.assertTrue(any("Latin 'H'" in f["explanation"] for f in report["findings"]))
        self.assertTrue(any("Latin 'P'" in f["explanation"] for f in report["findings"]))
        self.assertEqual(sum(f["code"] == "mixed_script" for f in report["findings"]), 0)

    def test_08_zero_width_inventory_with_offsets(self) -> None:
        controls = ["\u200b", "\u200c", "\u200d", "\u2060", "\ufeff"]
        report = scan_text("a" + "".join(controls) + "b")
        found = [f for f in report["findings"] if f["code"] == "zero_width"]
        self.assertEqual(len(found), 5)
        self.assertEqual([f["offset"] for f in found], [1, 2, 3, 4, 5])
        self.assertEqual([f["codepoint"] for f in found], ["U+200B", "U+200C", "U+200D", "U+2060", "U+FEFF"])
        self.assertEqual(report["summary"]["by_code"]["zero_width"], 5)

    def test_09_bidi_control_inventory(self) -> None:
        controls = [chr(value) for value in range(0x202A, 0x202F)] + [chr(value) for value in range(0x2066, 0x206A)]
        report = scan_text("".join(controls))
        found = [f for f in report["findings"] if f["code"] == "bidi_control"]
        self.assertEqual(len(found), 9)
        self.assertEqual([f["codepoint"] for f in found], ["U+202A", "U+202B", "U+202C", "U+202D", "U+202E", "U+2066", "U+2067", "U+2068", "U+2069"])
        self.assertEqual([f["offset"] for f in found], list(range(9)))

    def test_10_fullwidth_ascii_and_fullwidth_digits_overlap(self) -> None:
        report = scan_text("\uff21\uff22\uff11\uff12\u0661\u06f2")
        codes = [f["code"] for f in report["findings"]]
        self.assertEqual(codes.count("fullwidth_ascii"), 4)
        self.assertEqual(codes.count("non_ascii_digit"), 4)
        fullwidth = [f for f in report["findings"] if f["code"] == "fullwidth_ascii"]
        self.assertEqual([f["offset"] for f in fullwidth], [0, 1, 2, 3])
        self.assertIn("ASCII '1'", fullwidth[2]["explanation"])
        self.assertIn("decimal value 1", next(f for f in report["findings"] if f["codepoint"] == "U+0661")["explanation"])

    def test_11_non_ascii_digits_only(self) -> None:
        report = scan_text("\u0660\u0661\u0967\U0001D7CE")
        found = [f for f in report["findings"] if f["code"] == "non_ascii_digit"]
        self.assertEqual(len(found), 4)
        self.assertEqual([f["codepoint"] for f in found], ["U+0660", "U+0661", "U+0967", "U+1D7CE"])
        self.assertNotIn("fullwidth_ascii", {f["code"] for f in report["findings"]})

    def test_12_crlf_tab_and_codepoint_columns(self) -> None:
        report = scan_text("x\t\u0430\r\nz\r\n\u200b")
        found = [(f["code"], f["line"], f["column"], f["offset"]) for f in report["findings"]]
        self.assertEqual(found, [("homoglyph", 1, 3, 2), ("zero_width", 3, 1, 8)])
        self.assertEqual(report["summary"]["lines"], 3)

    def test_13_punycode_label_is_decoded_locally_without_network(self) -> None:
        with mock.patch.object(socket, "socket", side_effect=AssertionError("no network allowed")):
            report = scan_text("visit xn--bcher-kva.example today")
        found = [f for f in report["findings"] if f["code"] == "punycode"]
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["token"], "xn--bcher-kva")
        self.assertEqual(found[0]["decoded"], "b\u00fccher")
        self.assertIn("b\u00fccher", found[0]["explanation"])
        self.assertEqual(found[0]["offset"], 6)
        self.assertEqual(found[0]["column"], 7)
        self.assertEqual(decode_punycode_label("XN--BCHER-KVA"), "b\u00fccher")

    def test_14_report_schema_and_stable_sorting(self) -> None:
        report = scan_text("\u0430\u200b")
        self.assertEqual(set(report), {"tool", "version", "source", "summary", "findings"})
        self.assertEqual(set(report["summary"]), {"findings", "suspicious", "characters", "lines", "by_code"})
        self.assertEqual(set(report["findings"][0]), {"code", "line", "column", "offset", "token", "codepoint", "explanation", "decoded"})
        self.assertEqual([f["code"] for f in report["findings"]], ["homoglyph", "zero_width"])
        self.assertIsNone(report["findings"][0]["decoded"])
        self.assertEqual(report["source"], "text")

    def test_15_pure_cyrillic_has_no_mixed_script_but_is_still_screened(self) -> None:
        report = scan_text("\u043f\u0440\u0438\u0432\u0435\u0442")
        self.assertNotIn("mixed_script", {f["code"] for f in report["findings"]})
        self.assertIn("homoglyph", {f["code"] for f in report["findings"]})


class DomainAndUrlTests(unittest.TestCase):
    def test_16_domain_validation_accepts_idna_and_strict_punycode(self) -> None:
        validate_domain("b\u00fccher.de")
        validate_domain("EXAMPLE.com.")
        report = audit_domain("xn--bcher-kva.de")
        punycode = [f for f in report["findings"] if f["code"] == "punycode"]
        self.assertEqual(punycode[0]["decoded"], "b\u00fccher")
        self.assertEqual(report["source"], "domain")

    def test_17_invalid_domains_are_rejected(self) -> None:
        invalid = ["", "\u200b" + "example.com", "-bad.example", "bad-.example", "a..example", "bad_host.example", "exa mple.com", "xn--", "a" * 64 + ".example"]
        for name in invalid:
            with self.subTest(name=name), self.assertRaises(InputError):
                audit_domain(name)

    def test_18_url_screening_and_validation(self) -> None:
        with mock.patch.object(socket, "socket", side_effect=AssertionError("no network allowed")):
            clean = audit_url("https://b\u00fccher.example/path?x=1#frag")
            flagged = audit_url("https://xn--bcher-kva.example/path")
        self.assertFalse(clean["summary"]["suspicious"])
        self.assertTrue(flagged["summary"]["suspicious"])
        self.assertTrue(any(f["code"] == "punycode" for f in flagged["findings"]))
        validate_url("https://example.com:8443/a?b=c#d")

    def test_19_invalid_urls_are_rejected(self) -> None:
        invalid = ["", "ftp://example.com/a", "https:///missing-host", "https://exa mple.com/", "https://example.com:bad/", "http://[broken", "https://-bad.example/", "https://\u200bexample.com/"]
        for url in invalid:
            with self.subTest(url=url), self.assertRaises(InputError):
                audit_url(url)


class CliTests(unittest.TestCase):
    def test_20_cli_inline_text_statuses_and_json(self) -> None:
        status, output, error = run_cli("Hello world")
        self.assertEqual(status, 0)
        self.assertEqual(error, "")
        parsed = json.loads(output)
        self.assertEqual(parsed["source"], "text")
        self.assertFalse(parsed["summary"]["suspicious"])
        status, output, error = run_cli("p\u0430ypal")
        self.assertEqual(status, 1)
        self.assertEqual(error, "")
        parsed = json.loads(output)
        self.assertTrue(any(f["code"] == "homoglyph" for f in parsed["findings"]))

    def test_21_cli_domain_valid_invalid_and_unicode(self) -> None:
        status, output, error = run_cli("--domain", "xn--bcher-kva.de")
        self.assertEqual((status, error), (1, ""))
        self.assertEqual(json.loads(output)["source"], "domain")
        status, output, error = run_cli("--domain", "b\u00fccher.de")
        self.assertEqual((status, error), (0, ""))
        self.assertEqual(json.loads(output)["findings"], [])
        for invalid in ("bad_domain.test", "https://example.com/path", ""):
            with self.subTest(invalid=invalid):
                status, output, error = run_cli("--domain", invalid)
                self.assertEqual(status, 2)
                self.assertEqual(output, "")
                self.assertEqual(json.loads(error)["error"]["code"], "invalid_domain")

    def test_22_cli_url_valid_invalid_and_suspicious(self) -> None:
        status, output, error = run_cli("--url", "https://example.com/hello")
        self.assertEqual((status, error), (0, ""))
        self.assertEqual(json.loads(output)["source"], "url")
        status, output, error = run_cli("--url", "https://xn--bcher-kva.example/")
        self.assertEqual((status, error), (1, ""))
        self.assertEqual(json.loads(output)["findings"][0]["code"], "punycode")
        status, output, error = run_cli("--url", "ftp://example.com/file")
        self.assertEqual((status, output), (2, ""))
        self.assertEqual(json.loads(error)["error"]["code"], "invalid_url")

    def test_23_cli_stdin_text_and_bytes(self) -> None:
        status, output, error = run_cli("-", stdin=io.StringIO("hello"))
        self.assertEqual((status, error), (0, ""))
        self.assertEqual(json.loads(output)["source"], "stdin")
        status, output, error = run_cli("-", stdin=io.BytesIO(b"\xef\xbb\xbfplain"))
        self.assertEqual((status, error), (1, ""))
        report = json.loads(output)
        self.assertEqual(report["findings"][0]["code"], "zero_width")
        self.assertEqual(report["findings"][0]["offset"], 0)
        status, output, error = run_cli("--file", "-", stdin=io.BytesIO("java\u200bscript".encode("utf-8")))
        self.assertEqual(status, 1)
        self.assertEqual(json.loads(output)["findings"][0]["column"], 5)

    def test_24_cli_file_is_read_only_and_json_preserves_text(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "message.txt"
            original = "Hello\nbad p\u0430ypal\n".encode("utf-8")
            path.write_bytes(original)
            status, output, error = run_cli("--file", str(path))
            self.assertEqual(status, 1)
            self.assertEqual(error, "")
            self.assertEqual(path.read_bytes(), original)
            report = json.loads(output)
            self.assertEqual(report["source"], "file")
            homoglyph = next(f for f in report["findings"] if f["code"] == "homoglyph")
            self.assertEqual(homoglyph["line"], 2)
            self.assertEqual(homoglyph["column"], 6)

    def test_25_cli_bad_utf8_and_missing_file_exit_two_without_echo(self) -> None:
        status, output, error = run_cli("-", stdin=io.BytesIO(b"\xff\xfe"))
        self.assertEqual(status, 2)
        self.assertEqual(output, "")
        self.assertEqual(json.loads(error)["error"]["code"], "invalid_encoding")
        self.assertNotIn("\ufffd", error)
        with tempfile.TemporaryDirectory() as temp:
            bad = Path(temp) / "bad.txt"
            bad.write_bytes(b"secret\xff")
            status, output, error = run_cli("--file", str(bad))
            self.assertEqual((status, output), (2, ""))
            self.assertEqual(json.loads(error)["error"]["code"], "invalid_encoding")
            self.assertNotIn("secret", error)
        status, output, error = run_cli("--file", str(Path(temp) / "missing.txt"))
        self.assertEqual((status, output), (2, ""))
        self.assertEqual(json.loads(error)["error"]["code"], "read_error")

    def test_26_cli_argument_errors_are_exit_two(self) -> None:
        for arguments in ((), ("hello", "--domain", "example.com"), ("hello", "--file", "x.txt")):
            with self.subTest(arguments=arguments):
                captured = io.StringIO()
                with contextlib.redirect_stderr(captured), self.assertRaises(SystemExit) as caught:
                    main(list(arguments), stdin=io.StringIO(""), stdout=io.StringIO(), stderr=io.StringIO())
                self.assertEqual(caught.exception.code, 2)
                self.assertIn("error:", captured.getvalue())

    def test_27_cli_clean_chinese_and_greek_mixed(self) -> None:
        status, output, error = run_cli("\u4f60\u597d,\u4e16\u754c")
        self.assertEqual((status, error), (0, ""))
        status, output, error = run_cli("l\u03bfgin")
        self.assertEqual((status, error), (1, ""))
        codes = {f["code"] for f in json.loads(output)["findings"]}
        self.assertEqual(codes, {"homoglyph", "mixed_script"})

    def test_28_package_smoke_imports(self) -> None:
        import glyphguard
        self.assertTrue(glyphguard.__version__)


if __name__ == "__main__":
    unittest.main()
