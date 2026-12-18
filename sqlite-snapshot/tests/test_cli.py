import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from sqlite_snapshot import main, snapshot


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = Path(self.tmp.name) / 'db.sqlite'
        con = sqlite3.connect(self.db)
        con.executescript("CREATE TABLE parent(id INTEGER PRIMARY KEY, label TEXT NOT NULL); CREATE TABLE child(id INTEGER, pid INTEGER REFERENCES parent(id)); CREATE INDEX child_pid ON child(pid); CREATE VIEW child_view AS SELECT id FROM child; INSERT INTO parent VALUES(1, 'secret');")
        con.commit(); con.close()

    def test_tables_and_view_listed(self):
        names = [o['name'] for o in snapshot(str(self.db))['objects']]
        self.assertEqual(names, ['child', 'child_view', 'parent'])

    def test_column_metadata(self):
        o = next(o for o in snapshot(str(self.db))['objects'] if o['name'] == 'parent')
        self.assertEqual([c['name'] for c in o['columns']], ['id', 'label'])
        self.assertEqual(o['columns'][1]['type'], 'TEXT')

    def test_primary_key_position(self):
        o = snapshot(str(self.db))['objects'][2]
        self.assertEqual(o['columns'][0]['primary_key_position'], 1)

    def test_index_metadata(self):
        o = next(o for o in snapshot(str(self.db))['objects'] if o['name'] == 'child')
        self.assertIn('child_pid', [x['name'] for x in o['indexes']])

    def test_foreign_key_metadata(self):
        o = next(o for o in snapshot(str(self.db))['objects'] if o['name'] == 'child')
        self.assertEqual(o['foreign_keys'][0]['table'], 'parent')

    def test_counts_optional(self):
        plain = snapshot(str(self.db))
        counted = snapshot(str(self.db), True)
        self.assertNotIn('row_count', plain['objects'][0])
        parent = next(o for o in counted['objects'] if o['name'] == 'parent')
        self.assertEqual(parent['row_count'], 1)

    def test_sqlite_internal_objects_omitted(self):
        con = sqlite3.connect(self.db); con.execute('CREATE TABLE ordinary(x)'); con.commit(); con.close()
        self.assertFalse(any(o['name'].startswith('sqlite_') for o in snapshot(str(self.db))['objects']))

    def test_quoted_table_and_column_identifiers(self):
        con = sqlite3.connect(self.db); con.execute('CREATE TABLE "odd""table" ("col""name" TEXT)'); con.commit(); con.close()
        obj = next(o for o in snapshot(str(self.db))['objects'] if o['name'] == 'odd"table')
        self.assertEqual(obj['columns'][0]['name'], 'col"name')

    def test_missing_file_rejected_without_creation(self):
        missing = Path(self.tmp.name) / 'missing.db'
        with self.assertRaises(FileNotFoundError): snapshot(str(missing))
        self.assertFalse(missing.exists())

    def test_export_contains_no_data_rows(self):
        text = json.dumps(snapshot(str(self.db)))
        self.assertNotIn('secret', text)

    def test_subprocess_cli_success(self):
        p = subprocess.run([sys.executable, '-B', '-m', 'sqlite_snapshot', str(self.db)], cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn('child_view', json.loads(p.stdout)['objects'][1]['name'])

    def test_subprocess_cli_failure(self):
        missing = str(Path(self.tmp.name) / 'absent.db')
        p = subprocess.run([sys.executable, '-B', '-m', 'sqlite_snapshot', missing], cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True)
        self.assertEqual(p.returncode, 2)
        self.assertIn('does not exist', p.stderr)

    def test_cli_help(self):
        p = subprocess.run([sys.executable, '-B', '-m', 'sqlite_snapshot', '--help'], cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0)
        self.assertIn('--counts', p.stdout)

    def test_read_only_non_destructive(self):
        before = self.db.stat().st_size
        snapshot(str(self.db), True)
        self.assertEqual(self.db.stat().st_size, before)

    def test_main_error_status(self):
        self.assertEqual(main([str(Path(self.tmp.name) / 'none')]), 2)


if __name__ == '__main__': unittest.main()
