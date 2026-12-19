"""Unit and CLI tests for html-sanity."""
from __future__ import annotations
import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from html_sanity import check_html
from html_sanity.__main__ import main
from html_sanity.core import CHECK_CODES, VOID_ELEMENTS

PROJECT_ROOT = Path(__file__).resolve().parents[1]
GOOD = '<!doctype html><html lang="en"><head><title>Demo</title></head><body><main><h1>Title</h1><h2>Sub</h2><img src="a.png" alt="A"><p>Text</p><a href="https://example.test">go</a></main></body></html>'

def run_cli(*args: str, stdin_text: str = '') -> tuple[int, str, str]:
    stdout, stderr = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        code = main(list(args)) if args else main([])
    return code, stdout.getvalue(), stderr.getvalue()

def codes(source: str) -> list[str]:
    return [item['code'] for item in check_html(source)['findings']]

class CoreTests(unittest.TestCase):
    def test_clean_document_is_clean(self):
        report = check_html(GOOD, 'good.html')
        self.assertEqual(report['findings'], [])
        self.assertEqual(report['summary']['total'], 0)
        self.assertEqual(report['summary']['by_code'], {})
        self.assertEqual(set(report['summary']), {'total', 'errors', 'warnings', 'by_code'})

    def test_void_elements_do_not_need_closing_tags(self):
        for tag in sorted(VOID_ELEMENTS):
            with self.subTest(tag=tag):
                extra = ' alt="ok"' if tag == 'img' else ''
                self.assertEqual(codes(f'<!doctype html><html lang="en"><body><{tag}{extra}></body></html>'), [])

    def test_unclosed_regular_tag_is_reported(self):
        report = check_html('<div><p>text</p></div>')
        self.assertEqual(report['findings'], [])
        self.assertEqual(codes('<div><span>text</div>'), ['unclosed_tag', 'mismatched_tag'])
        unclosed = check_html('<html lang="en"><body><p>x</p></body></html><main>')
        self.assertEqual([f['code'] for f in unclosed['findings']], ['unclosed_tag'])
        self.assertEqual(unclosed['findings'][0]['tag'], 'main')

    def test_unmatched_closing_tag_is_reported(self):
        report = check_html('<div></span></div>')
        self.assertEqual([f['code'] for f in report['findings']], ['mismatched_tag'])
        self.assertEqual(report['findings'][0]['tag'], 'span')
        self.assertEqual(report['findings'][0]['line'], 1)

    def test_tag_names_are_case_insensitive(self):
        self.assertEqual(codes('<!doctype html><HTML LANG="en"><BODY><DIV>x</div></body></html>'), [])

    def test_self_closing_syntax_closes_element(self):
        self.assertEqual(codes('<!doctype html><html lang="en"><body><div/></body></html>'), [])

    def test_script_and_style_contents_are_not_parsed_as_markup(self):
        source = '<!doctype html><html lang="en"><head><style>.x::before { content: "<img src=x>"; }</style><script>if (a < b) { document.write("<div>"); }</script></head><body></body></html>'
        self.assertEqual(codes(source), [])

    def test_duplicate_id_and_position(self):
        source = '<div id="x"></div>\n<div id="x"></div>'
        found = [f for f in check_html(source)['findings'] if f['code'] == 'duplicate_id']
        self.assertEqual(len(found), 1)
        self.assertEqual((found[0]['line'], found[0]['column']), (2, 1))
        self.assertEqual(found[0]['tag'], 'div')
        self.assertEqual(found[0]['attribute'], 'id')

    def test_duplicate_attributes_keep_first_value(self):
        report = check_html('<a href="https://example.test" href="#">go</a>')
        self.assertEqual([f['code'] for f in report['findings']], ['duplicate_attribute'])
        self.assertEqual(report['findings'][0]['attribute'], 'href')
        self.assertNotIn('placeholder_href', [f['code'] for f in report['findings']])

    def test_img_requires_alt_but_accepts_empty_alt(self):
        self.assertIn('img_missing_alt', codes('<img src="x.png">'))
        self.assertEqual(codes('<img src="x.png" alt="">'), [])
        self.assertEqual(codes('<img src="x.png" alt="Logo">'), [])

    def test_html_requires_nonempty_lang(self):
        self.assertEqual(codes('<html><body></body></html>'), ['html_missing_lang'])
        self.assertEqual(codes('<html lang="  "><body></body></html>'), ['html_missing_lang'])
        self.assertEqual(codes('<html lang="zh-CN"><body></body></html>'), [])

    def test_heading_skip_is_a_warning(self):
        report = check_html('<h1>One</h1><h3>Three</h3>')
        self.assertEqual([f['code'] for f in report['findings']], ['heading_skip'])
        self.assertEqual(report['findings'][0]['severity'], 'warning')
        self.assertEqual(report['summary']['warnings'], 1)
        self.assertEqual(report['summary']['errors'], 0)
        self.assertEqual(codes('<h2>Two</h2><h1>One</h1><h2>Two</h2><h3>Three</h3>'), [])

    def test_link_hygiene_checks(self):
        for href, expected in (('', 'empty_href'), ('   ', 'empty_href'), ('javascript:void(0)', 'javascript_href'), ('#', 'placeholder_href')):
            with self.subTest(href=href):
                self.assertIn(expected, codes(f'<a href="{href}">x</a>'))
        self.assertEqual(codes('<a href="https://example.test">x</a>'), [])
        self.assertIn('javascript_href', codes('<a href="  JaVaScRiPt:alert(1)">x</a>'))
        self.assertEqual(codes('<a name="anchor">x</a>'), [])

    def test_findings_are_sorted_and_positions_are_one_based(self):
        source = '<html>\n<body><img src="x"></body>\n</html>'
        report = check_html(source, 'page.html')
        self.assertEqual({f['code'] for f in report['findings']}, {'html_missing_lang', 'img_missing_alt'})
        for finding in report['findings']:
            self.assertEqual(finding['file'], 'page.html')
            self.assertGreaterEqual(finding['line'], 1)
            self.assertGreaterEqual(finding['column'], 1)
        self.assertEqual(report, check_html(source, 'page.html'))
        self.assertEqual(report['summary']['by_code'], {'html_missing_lang': 1, 'img_missing_alt': 1})
        self.assertEqual(set(CHECK_CODES), {'duplicate_attribute','duplicate_id','empty_href','heading_skip','html_missing_lang','img_missing_alt','javascript_href','mismatched_tag','placeholder_href','unclosed_tag'})

    def test_check_sources_aggregates_files(self):
        from html_sanity import check_sources
        report = check_sources([('a.html', '<html><body></body></html>'), ('b.html', '<img src="x">')])
        self.assertEqual(report['summary']['total'], 2)
        self.assertEqual([f['file'] for f in report['findings']], ['a.html', 'b.html'])
        with self.assertRaises(TypeError):
            check_html(None)

class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def _run_sub(self, *args, input_bytes=None):
        return subprocess.run([sys.executable, '-B', '-m', 'html_sanity', *args], cwd=PROJECT_ROOT, input=input_bytes, capture_output=True, check=False)

    def test_cli_clean_file_exit_zero(self):
        path = self.root / 'good.html'
        path.write_text(GOOD, encoding='utf-8')
        proc = self._run_sub(str(path))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(json.loads(proc.stdout.decode('utf-8'))['findings'], [])

    def test_cli_finding_file_exit_one_and_read_only(self):
        path = self.root / 'bad.html'
        original = '<html><img src="x"></html>'.encode('utf-8')
        path.write_bytes(original)
        proc = self._run_sub(str(path))
        self.assertEqual(proc.returncode, 1, proc.stderr)
        report = json.loads(proc.stdout.decode('utf-8'))
        self.assertEqual(report['findings'][0]['file'], str(path))
        self.assertIn('img_missing_alt', {f['code'] for f in report['findings']})
        self.assertEqual(path.read_bytes(), original)

    def test_cli_stdin_default_and_dash(self):
        payload = b'<html><body></body></html>'
        for args in ((), ('-',)):
            with self.subTest(args=args):
                proc = self._run_sub(*args, input_bytes=payload)
                self.assertEqual(proc.returncode, 1)
                parsed = json.loads(proc.stdout.decode('utf-8'))
                self.assertEqual(parsed['findings'][0]['file'], '<stdin>')
                self.assertEqual(parsed['findings'][0]['code'], 'html_missing_lang')

    def test_cli_unicode_is_ascii_escaped_and_parses(self):
        proc = self._run_sub('-', input_bytes='<p>你好</p>'.encode('utf-8'))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertTrue(proc.stdout.isascii())
        self.assertEqual(json.loads(proc.stdout.decode('ascii'))['findings'], [])

    def test_cli_missing_file_and_invalid_utf8_exit_two(self):
        bad = self.root / 'bad.html'
        bad.write_bytes(b'\xff')
        for p in (self.root / 'absent.html', bad):
            with self.subTest(path=p):
                proc = self._run_sub(str(p))
                self.assertEqual(proc.returncode, 2)
                self.assertEqual(proc.stdout, b'')
                self.assertTrue(proc.stderr)

    def test_cli_multiple_files_and_read_error(self):
        a = self.root / 'a.html'
        b = self.root / 'b.html'
        a.write_text('<html><body></body></html>', encoding='utf-8')
        b.write_text('<img src="x">', encoding='utf-8')
        proc = self._run_sub(str(a), str(b))
        self.assertEqual(proc.returncode, 1, proc.stderr)
        report = json.loads(proc.stdout.decode('utf-8'))
        self.assertEqual(report['summary']['total'], 2)
        self.assertEqual([f['file'] for f in report['findings']], [str(a), str(b)])
        missing = self._run_sub(str(a), str(self.root / 'missing.html'))
        self.assertEqual(missing.returncode, 2)
        self.assertEqual(missing.stdout, b'')

    def test_cli_returns_two_for_unknown_option(self):
        proc = self._run_sub('--unknown')
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(proc.stdout, b'')

if __name__ == '__main__':
    unittest.main()
