# openapi-ref

[English](README.md) | [简体中文](README.zh-CN.md)

用于 OpenAPI 3.x **JSON** 文档的离线、零依赖检查器（YAML 不在本工具的范围内）。它会扫描文档中的所有 `$ref` 字符串，并报告本地引用失败以及常见结构和操作问题。它不会发起网络请求，也不会修改输入文件。

## 用法

```sh
python -B -m openapi_ref openapi.json
python -B -m openapi_ref - < openapi.json
```

输出为确定性的 JSON，包含 `refs_total`、`refs_local_resolved`、`summary`（`total`、`errors`、`warnings`），以及按序排列的 `findings` 条目；每个条目包含 `code`、`severity`、`path` 和 `detail`。

没有发现时退出状态为 `0`；存在一条或多条发现时为 `1`；输入不可读、UTF-8 无效、JSON 无效、JSON 对象键重复或 JSON 数值非有限时为 `2`。输入错误诊断会以简洁 JSON 写入 stderr，且不会回显输入内容。

## 检查项

- **本地 JSON Pointer 引用**：解析文档中每个以 `#` 开头的 `$ref` 字符串。片段指针使用 RFC 6901 标准 token 反转义（`~1` 转为 `/`，`~0` 转为 `~`；无效转义会报错）。缺失目标或非字符串 `$ref` 值会被报告。只遍历文档结构，因此循环引用图也能处理，不会解析或展开被引用的值。
- **外部引用**：`http://`、`https://`、相对文件路径及任何其它非本地 `$ref` 字符串都会作为 `external_ref_not_checked` 警告报告；工具不会获取或打开它们。
- **文档结构**：要求 `openapi` 为匹配 `3.x.y` 的字符串，`info` 为包含非空 `title` 和 `version` 的对象，且 `paths` 为对象；同时检查 `paths` 是否为映射。
- **操作**：识别 `get`、`put`、`post`、`delete`、`options`、`head`、`patch` 和 `trace`。会报告重复的 `operationId`、没有非空 `responses` 对象的操作、`{placeholders}` 缺少路径参数声明、模板中未使用的路径参数，以及未标记为 `required: true` 的路径参数。

严重级别值为 `error` 和 `warning`。JSON 报告稳定且仅含 ASCII 字符。本工具专注于结构检查，并非完整的 OpenAPI 验证器；不会展开 `$ref` 值以进行语义验证。

## 测试

```sh
python -B -m unittest discover -s tests -v
```

Python 3.10+，仅使用标准库。采用 MIT 许可证；详见 `LICENSE`。
