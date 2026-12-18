from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path
from urllib.parse import quote


def quote_identifier(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def snapshot(path: str, counts: bool = False) -> dict:
    file_path = Path(path).expanduser()
    if not file_path.is_file():
        raise FileNotFoundError('database file does not exist or is not a regular file')
    uri = 'file:' + quote(str(file_path.resolve()).replace('\\', '/'), safe='/:') + '?mode=ro'
    connection = sqlite3.connect(uri, uri=True)
    connection.row_factory = sqlite3.Row
    try:
        objects = connection.execute(
            "SELECT type, name, tbl_name, sql FROM sqlite_schema "
            "WHERE type IN ('table', 'view') AND name NOT LIKE 'sqlite_%' "
            "ORDER BY name COLLATE BINARY, type COLLATE BINARY"
).fetchall()
        result_objects = []
        for obj in objects:
            name = obj['name']
            qname = quote_identifier(name)
            columns = []
            for col in connection.execute(f'PRAGMA table_xinfo({qname})'):
                columns.append({
                    'cid': col['cid'], 'name': col['name'], 'type': col['type'],
                    'notnull': bool(col['notnull']), 'default': col['dflt_value'],
                    'primary_key_position': col['pk'], 'hidden': col['hidden']
                })
            indexes = []
            if obj['type'] == 'table':
                for idx in connection.execute(f'PRAGMA index_list({qname})'):
                    idx_name = idx['name']
                    idx_info = connection.execute(f'PRAGMA index_xinfo({quote_identifier(idx_name)})').fetchall()
                    indexes.append({
                        'name': idx_name, 'unique': bool(idx['unique']),
                        'origin': idx['origin'], 'partial': bool(idx['partial']),
                        'columns': [r['name'] for r in idx_info if r['key'] and r['name'] is not None]
                    })
            indexes.sort(key=lambda x: x['name'])
            foreign_keys = []
            if obj['type'] == 'table':
                for fk in connection.execute(f'PRAGMA foreign_key_list({qname})'):
                    foreign_keys.append({
                        'id': fk['id'], 'sequence': fk['seq'], 'table': fk['table'],
                        'from': fk['from'], 'to': fk['to'], 'on_update': fk['on_update'],
                        'on_delete': fk['on_delete'], 'match': fk['match']
                    })
            foreign_keys.sort(key=lambda x: (x['id'], x['sequence']))
            item = {
                'type': obj['type'], 'name': name, 'table_name': obj['tbl_name'],
                'sql': obj['sql'], 'columns': columns, 'indexes': indexes,
                'foreign_keys': foreign_keys
            }
            if counts and obj['type'] == 'table':
                item['row_count'] = connection.execute(f'SELECT COUNT(*) FROM {qname}').fetchone()[0]
            result_objects.append(item)
        return {'schema_version': connection.execute('PRAGMA schema_version').fetchone()[0], 'objects': result_objects}
    finally:
        connection.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog='sqlite_snapshot', description='Export SQLite schema metadata as stable JSON.')
    parser.add_argument('database', help='path to an existing SQLite database')
    parser.add_argument('--counts', action='store_true', help='include row counts for tables (scans tables)')
    args = parser.parse_args(argv)
    try:
        data = snapshot(args.database, args.counts)
    except FileNotFoundError:
        print('sqlite_snapshot: database file does not exist or is not a regular file', file=sys.stderr)
        return 2
    except (OSError, sqlite3.Error, ValueError) as exc:
        print(f'sqlite_snapshot: unable to read database ({type(exc).__name__})', file=sys.stderr)
        return 2
    print(json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())