# eml-audit

[English](README.md) | [简体中文](README.zh-CN.md)

用于 UTF-8 RFC 5322 `.eml` 邮件的离线隐私友好型元数据审计工具。运行时代码仅使用 Python 标准库（Python 3.10+）。它不会执行 HTML 或脚本，不发送网络流量，不会为输出而提取或解码附件载荷内容，也不会修改输入文件。

## 用法

```sh
python -B -m eml_audit message.eml
python -B -m eml_audit - < message.eml
python -B -m eml_audit message.eml --max-attachment-bytes 1048576
```

默认输入为标准输入（`-`）。JSON 输出包括：

- `headers`：解码后的 `from`、`to`、`subject`、`date` 和 `message_id` 值，每项最多 200 个字符；缺失值为 `null`。
- `attachments`：每个附件的文件名（可用时会解码）、小写形式的内容类型，以及解码后的载荷字节数；`oversized` 标记超过上限的载荷。
- `authentication_results`：从 `Authentication-Results` 标头中读取 `spf`、`dkim` 和 `dmarc` 各机制最新的 `pass`/fail/unknown 状态。`unknown` 表示未报告可识别的状态；这不是实时认证结果。
- `findings`：包含 `code`、`severity` 和 `detail` 的结构化条目。
- `summary`：发现项、警告、错误、附件及超限附件的计数。

## 检查项与退出状态

以下情况会产生警告：缺少 `From`、`To`、`Subject` 或 `Date`；`From` 标头中没有可用地址或包含多个不同地址；`Reply-To` 或 `Return-Path` 的域名与 `From` 中的域名不同；附件大于 `--max-attachment-bytes`（默认解码后大小为 20 MiB）。域名比较不区分大小写。地址解析和 RFC 5322 的细节由 Python 标准 email 包处理。

退出状态：报告无问题时为 `0`；存在任何警告或错误发现项时为 `1`；输入不可读、UTF-8 无效、输入为空、输入格式错误或内容并非邮件、参数无效时为 `2`。错误时不会转储邮件正文。

## 隐私与限制

附件元数据包括名称、MIME 类型和计算得出的解码后大小；不会输出附件正文或 HTML/文本正文。Base64 和 quoted-printable 的大小在不完整解码内容的情况下计算。遍历 MIME 容器时不会解压归档文件，也不会进入嵌入的 `message/rfc822` 附件。解码邮件中的标头会清理为单行，并截断至 200 个字符。标头仍可能包含电子邮件地址等敏感标识符，因此应将 JSON 视为已采集的元数据。这是一款轻量级初筛工具，并非 RFC 验证器、垃圾邮件分类器、恶意软件扫描器或密码学签名验证器。

## 测试

```sh
python -B -m unittest discover -s tests -v
```

采用 MIT 协议；详见 `LICENSE`。
