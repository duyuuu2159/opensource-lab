import io
import json
import tempfile
import unittest
from pathlib import Path

from ini_sanity import audit_text, main


class AuditTextTests(unittest.TestCase):
    def codes(self, text, **kwargs):
        report = audit_text(text, **kwargs)
        return [finding['code'] for finding in report['findings']]

    def test_clean_ini_has_no_findings(self):
        report = audit_text('[server]\nhost = localhost\nport: 8080\n')
        self.assertEqual(report['findings'], [])
        self.assertEqual(report['sections'][0]['options'][0], {'name': 'host', 'value': 'localhost'})

    def test_duplicate_section_is_reported(self):
        self.assertIn('duplicate_section', self.codes('[x]\na=1\n[x]\nb=2\n'))

    def test_duplicate_option_is_case_insensitive_by_default(self):
        self.assertIn('duplicate_option', self.codes('[x]\nName=1\nname=2\n'))

    def test_case_sensitive_option_names_are_distinct(self):
        self.assertNotIn('duplicate_option', self.codes('[x]\nName=1\nname=2\n', case_sensitive=True))

    def test_empty_section_is_reported(self):
        self.assertIn('empty_section', self.codes('[empty]\n[next]\na=1\n'))

    def test_no_value_option_is_a_finding_by_default(self):
        self.assertIn('no_value', self.codes('[x]\nflag\n'))

    def test_allow_no_value_suppresses_finding_and_keeps_null(self):
        report = audit_text('[x]\nflag\n', allow_no_value=True)
        self.assertNotIn('no_value', [item['code'] for item in report['findings']])
        self.assertIsNone(report['sections'][0]['options'][0]['value'])

    def test_sections_and_options_keep_input_order(self):
        report = audit_text('[b]\nz=1\na=2\n[a]\nx=3\n')
        self.assertEqual([item['name'] for item in report['sections']], ['b', 'a'])
        self.assertEqual([item['name'] for item in report['sections'][0]['options']], ['z', 'a'])

    def test_unicode_is_preserved(self):
        report = audit_text('[咖啡]\n饮品 = 拿铁\n')
        self.assertEqual(report['sections'][0]['name'], '咖啡')
        self.assertEqual(report['sections'][0]['options'][0]['value'], '拿铁')

    def test_syntax_error_raises_configparser_error(self):
        with self.assertRaises(Exception):
            audit_text('key=value\n')


class CliTests(unittest.TestCase):
    def invoke(self, args, stdin=None):
        stdout = io.StringIO()
        stderr = io.StringIO()
        status = main(args, stdin=stdin or io.StringIO(''), stdout=stdout, stderr=stderr)
        return status, stdout.getvalue(), stderr.getvalue()

    def test_stdin_bytes_and_bom(self):
        status, output, error = self.invoke(['-'], io.BytesIO(b'\xef\xbb\xbf[x]\na=1\n'))
        self.assertEqual((status, error), (0, ''))
        self.assertEqual(json.loads(output)['sections'][0]['name'], 'x')

    def test_utf8_bom_file(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'input.ini'
            source.write_bytes(b'\xef\xbb\xbf[section]\nkey=value\n')
            status, output, error = self.invoke([str(source)])
        self.assertEqual((status, error), (0, ''))
        self.assertEqual(json.loads(output)['sections'][0]['name'], 'section')

    def test_output_file_does_not_change_source(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'input.ini'
            destination = Path(directory) / 'report.json'
            original = '[x]\nkey=value\n'.encode()
            source.write_bytes(original)
            status, output, error = self.invoke(['--output', str(destination), str(source)])
            self.assertEqual(source.read_bytes(), original)
            self.assertTrue(destination.exists())
            self.assertEqual(output, '')
            self.assertEqual(error, '')
            self.assertEqual(json.loads(destination.read_text(encoding='utf-8'))['sections'][0]['name'], 'x')
            self.assertEqual(status, 0)

    def test_output_same_as_input_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'input.ini'
            original = '[x]\na=1\n'.encode()
            source.write_bytes(original)
            status, output, error = self.invoke(['--output', str(source), str(source)])
            self.assertEqual(status, 2)
            self.assertEqual(source.read_bytes(), original)
            self.assertEqual(output, '')
            self.assertIn('output path', error)

    def test_parse_error_returns_two_and_leaves_output_alone(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'bad.ini'
            destination = Path(directory) / 'report.json'
            destination.write_text('keep', encoding='utf-8')
            source.write_text('key=value\n', encoding='utf-8')
            status, output, error = self.invoke(['--output', str(destination), str(source)])
            self.assertEqual(status, 2)
            self.assertEqual(destination.read_text(encoding='utf-8'), 'keep')
            self.assertEqual(output, '')
            self.assertIn('ini-sanity:', error)

    def test_missing_input_returns_two(self):
        status, output, error = self.invoke(['missing-file.ini'])
        self.assertEqual(status, 2)
        self.assertEqual(output, '')
        self.assertIn('ini-sanity:', error)

    def test_invalid_utf8_returns_two(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'bad.ini'
            source.write_bytes(b'\xff')
            status, output, error = self.invoke([str(source)])
        self.assertEqual(status, 2)
        self.assertEqual(output, '')
        self.assertIn('ini-sanity:', error)

    def test_findings_return_one_with_json(self):
        status, output, error = self.invoke(['-'], io.StringIO('[empty]\n'))
        self.assertEqual(status, 1)
        self.assertEqual(error, '')
        self.assertIn('empty_section', [item['code'] for item in json.loads(output)['findings']])


if __name__ == '__main__':
    unittest.main()
