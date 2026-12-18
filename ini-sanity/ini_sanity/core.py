from __future__ import annotations

import argparse
import configparser
import json
import os
import sys
import tempfile
from pathlib import Path
from typing import TextIO


def _make_parser(case_sensitive: bool) -> configparser.ConfigParser:
    parser = configparser.ConfigParser(interpolation=None, strict=False, allow_no_value=True)
    if case_sensitive:
        parser.optionxform = str
    return parser


def _scan_findings(
    text: str, parser: configparser.ConfigParser, allow_no_value: bool
) -> list[dict[str, object]]:
    findings: list[dict[str, object]] = []
    section_lines: dict[str, int] = {}
    section_options: dict[str, set[str]] = {}
    current_section: str | None = None
    previous_indent: int | None = None

    for line_number, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith(('#', ';')):
            continue

        indent = len(line) - len(line.lstrip())
        if current_section is not None and previous_indent is not None and indent > previous_indent:
            continue

        section_match = parser.SECTCRE.match(stripped)
        if section_match is not None:
            section_name = section_match.group('header')
            previous_indent = None
            if section_name == parser.default_section:
                current_section = None
                continue
            if section_name in section_lines:
                findings.append({
                    'code': 'duplicate_section',
                    'line': line_number,
                    'section': section_name,
                    'message': f'duplicate section [{section_name}]',
                })
            else:
                section_lines[section_name] = line_number
                section_options[section_name] = set()
            current_section = section_name
            continue

        if current_section is None:
            previous_indent = indent
            continue

        delimiter_positions = [position for position in (line.find('='), line.find(':')) if position >= 0]
        has_value = bool(delimiter_positions)
        option_name = line[:min(delimiter_positions)].strip() if has_value else stripped
        previous_indent = indent
        if not option_name:
            continue

        normalized_name = parser.optionxform(option_name)
        known_options = section_options.setdefault(current_section, set())
        if normalized_name in known_options:
            findings.append({
                'code': 'duplicate_option',
                'line': line_number,
                'section': current_section,
                'option': normalized_name,
                'message': f'duplicate option {normalized_name!r} in section [{current_section}]',
            })
        else:
            known_options.add(normalized_name)

        if not has_value and not allow_no_value:
            findings.append({
                'code': 'no_value',
                'line': line_number,
                'section': current_section,
                'option': normalized_name,
                'message': f'option {normalized_name!r} has no value',
            })

    for section_name, line_number in section_lines.items():
        if not section_options.get(section_name):
            findings.append({
                'code': 'empty_section',
                'line': line_number,
                'section': section_name,
                'message': f'section [{section_name}] has no options',
            })

    findings.sort(key=lambda item: (int(item['line']), str(item['code']), str(item.get('section', '')), str(item.get('option', ''))))
    return findings


def audit_text(
    text: str, *, source: str = '<string>', allow_no_value: bool = False, case_sensitive: bool = False
) -> dict[str, object]:
    '''Parse and audit an INI document, raising ConfigParser errors on invalid syntax.'''
    parser = _make_parser(case_sensitive)
    parser.read_string(text, source=source)
    findings = _scan_findings(text, parser, allow_no_value)

    sections: list[dict[str, object]] = []
    for section_name in parser.sections():
        options: list[dict[str, object]] = []
        for option_name in parser._sections[section_name]:
            options.append({
                'name': option_name,
                'value': parser.get(section_name, option_name, raw=True),
            })
        sections.append({'name': section_name, 'options': options})

    return {'source': source, 'sections': sections, 'findings': findings}


def _read_input(file_name: str, stdin: TextIO) -> str:
    if file_name == '-':
        stream = getattr(stdin, 'buffer', None)
        contents = stream.read() if stream is not None else stdin.read()
        if isinstance(contents, bytes):
            return contents.decode('utf-8-sig')
        return contents[1:] if contents.startswith(chr(0xfeff)) else contents
    return Path(file_name).read_bytes().decode('utf-8-sig')


def _same_file(source_name: str, output_name: str) -> bool:
    source = Path(source_name).expanduser()
    output = Path(output_name).expanduser()
    try:
        if source.exists() and output.exists() and os.path.samefile(source, output):
            return True
    except OSError:
        pass
    return os.path.normcase(str(source.resolve(strict=False))) == os.path.normcase(str(output.resolve(strict=False)))


def _atomic_write(output_name: str, contents: str) -> None:
    destination = Path(output_name).expanduser()
    temporary_name: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode='w', encoding='utf-8', newline=chr(10), prefix=f'.{destination.name}.',
            suffix='.tmp', dir=destination.parent, delete=False,
        ) as temporary:
            temporary_name = temporary.name
            temporary.write(contents)
            temporary.flush()
            os.fsync(temporary.fileno())
        os.replace(temporary_name, destination)
        temporary_name = None
    finally:
        if temporary_name is not None:
            try:
                os.unlink(temporary_name)
            except OSError:
                pass


def _report_json(report: dict[str, object]) -> str:
    return json.dumps(report, ensure_ascii=False, indent=2) + chr(10)


def _build_argument_parser() -> argparse.ArgumentParser:
    argument_parser = argparse.ArgumentParser(prog='ini-sanity', description='Audit INI structure and emit a JSON report.')
    argument_parser.add_argument('file', nargs='?', default='-', help='INI file path, or - for standard input')
    argument_parser.add_argument('--allow-no-value', action='store_true', help='accept options that have no delimiter or value')
    argument_parser.add_argument('--case-sensitive', action='store_true', help='preserve option-name case when detecting duplicates')
    argument_parser.add_argument('--output', metavar='PATH', help='write JSON to PATH after a successful parse')
    return argument_parser


def main(
    argv: list[str] | None = None, *, stdin: TextIO | None = None, stdout: TextIO | None = None, stderr: TextIO | None = None
) -> int:
    stdin = sys.stdin if stdin is None else stdin
    stdout = sys.stdout if stdout is None else stdout
    stderr = sys.stderr if stderr is None else stderr
    arguments = _build_argument_parser().parse_args(argv)

    try:
        text = _read_input(arguments.file, stdin)
        report = audit_text(
            text, source='<stdin>' if arguments.file == '-' else arguments.file,
            allow_no_value=arguments.allow_no_value, case_sensitive=arguments.case_sensitive,
        )
        serialized = _report_json(report)
        if arguments.output:
            if arguments.file != '-' and _same_file(arguments.file, arguments.output):
                raise OSError('output path resolves to the input file')
            _atomic_write(arguments.output, serialized)
        else:
            stdout.write(serialized)
    except (OSError, UnicodeError, configparser.Error, ValueError) as error:
        print(f'ini-sanity: {error}', file=stderr)
        return 2

    return 1 if report['findings'] else 0


__all__ = ['audit_text', 'main']
