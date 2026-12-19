# sqlite-snapshot

[English](README.md) | [简体中文](README.zh-CN.md)

Read-only SQLite schema exporter for Python 3.10+. Uses only the standard library.

Exports tables and views, column metadata, indexes, foreign keys, and optionally table row counts. It never emits table data rows and excludes SQLite internal `sqlite_` objects.

```sh
python -m sqlite_snapshot path/to/existing.db
python -m sqlite_snapshot --counts path/to/existing.db
python -m sqlite_snapshot --help
python -m unittest discover -s tests -v
```

`--counts` runs `COUNT(*)` on each table. This scans large tables and can take substantial time and I/O. Without it, no table row counts are queried. The database is opened through SQLite URI `mode=ro`; missing paths are rejected rather than created. Schema and metadata are emitted as sorted, indented JSON; views have no count field.

Example:
```json
{
  "objects": [
    {
      "columns": [{"cid": 0, "default": null, "hidden": 0, "name": "id", "notnull": false, "primary_key_position": 1, "type": "INTEGER"}],
      "foreign_keys": [],
      "indexes": [],
      "name": "items",
      "row_count": 3,
      "sql": "CREATE TABLE items (id INTEGER PRIMARY KEY)",
      "table_name": "items",
      "type": "table"
    }
  ],
  "schema_version": 1
}
```

MIT licensed; see `LICENSE`.