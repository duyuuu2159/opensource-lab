# csv-sanity

[English](README.md) | [简体中文](README.zh-CN.md)

轻量、只读的 CSV 结构检查器。它使用 Python 标准库并输出 JSON 报告；不会改写输入文件。

## 要求

- Python 3.10 或更高版本
- 运行和测试均不依赖 Python 标准库以外的组件

## 运行

在此目录中运行：

```console
python -m csv_sanity data.csv
python -m csv_sanity --delimiter '\t' data.tsv
```

安装软件包后，对应命令为 `csv-sanity data.csv`。`--delimiter` 恰好接受一个字符，默认值为逗号。

第一个非空 CSV 记录作为表头。支持 UTF-8 和带 BOM 的 UTF-8 输入。跳过空物理行。仅当表头单元格恰好为空时，才报告表头为空；重复表头按完全相同且区分大小写的字符串判定。数据行计数包括字段数量不正确的非空记录。

## JSON 报告

无问题的文件会生成类似以下报告：

```json
{
  "file": "data.csv",
  "delimiter": ",",
  "has_header": true,
  "data_rows": 2,
  "field_count": 2,
  "empty_header_columns": [],
  "duplicate_headers": [],
  "mismatched_rows": [],
  "issues_found": false
}
```

`empty_header_columns` 包含从 1 开始的列号。`duplicate_headers` 中的每一项包含表头 `name` 及其从 1 开始的 `columns`。`mismatched_rows` 中的每一项包含 `physical_line`（记录起始物理行）、`physical_line_end`（记录结束物理行）、`expected_fields` 和 `actual_fields`。跨越多行物理行的带引号记录会同时报告起止行。

空文件没有表头，字段数和数据行数均为零。空白物理行不计为记录。

## 退出状态

- `0`：没有发现问题
- `1`：存在一个或多个空/重复表头，或字段数量不匹配
- `2`：输入/读取/UTF-8/CSV 解析错误，或命令行参数无效

读取或解码错误会连同源路径和详细信息写入标准错误。

## 测试

```console
python -m unittest discover -s tests -v
```

## 许可证

MIT；参见 [LICENSE](LICENSE)。
