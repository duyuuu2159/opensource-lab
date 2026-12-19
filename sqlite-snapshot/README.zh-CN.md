# sqlite-snapshot

[English](README.md) | [简体中文](README.zh-CN.md)

适用于 Python 3.10+ 的 SQLite 只读结构导出器。仅使用 Python 标准库。

导出表和视图、列元数据、索引、外键，并可选导出表行数。它不会输出表数据行，并会排除 SQLite 内部的 `sqlite_` 对象。

```sh
python -m sqlite_snapshot path/to/existing.db
python -m sqlite_snapshot --counts path/to/existing.db
python -m sqlite_snapshot --help
python -m unittest discover -s tests -v
```

`--counts` 会对每张表执行 `COUNT(*)`。该操作会扫描大型表，耗时和 I/O 开销可能很大。不使用该选项时，不会查询表行数。数据库通过 SQLite URI `mode=ro` 打开；路径不存在时会报错，而不会创建数据库。结构和元数据以排序、缩进后的 JSON 输出；视图对象没有计数字段。

示例：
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

采用 MIT 协议；详见 `LICENSE`。