# env-audit

[English](README.md) | [简体中文](README.zh-CN.md)

`env_audit` 将实际 `.env` 文件中的键与 `.env.example` 进行比较。它会报告缺失、多余和重复的键、无效键，以及不含 `=` 的非空行。它接受 `export ` 前缀，并忽略空行以及首个非空白字符为 `#` 的行。输入采用 UTF-8；接受 UTF-8 BOM。

报告、终端输出和 JSON 中都不会包含任何值。JSON 仅含键名和行号。键采用 shell 风格的标识符语法：首字符为 ASCII 字母或下划线，其后为 ASCII 字母、数字或下划线。这是按行执行的键审计器，并非 dotenv 求值器：它**不会**执行变量展开、引号解释、转义或行内注释解析。

## 运行

```sh
python -B -m env_audit --example .env.example --env .env
python -B -m env_audit --example .env.example --env .env --json
```

默认文件为 `.env.example` 和 `.env`。键匹配时退出状态为 `0`；存在审计发现项时为 `1`；输入不可读或无法解码时为 `2`。

JSON 示例（省略值）：

```json
{"duplicates":[{"key":"PORT","lines":[2,5]}],"errors":[{"file":"env","kind":"missing_equals","line":7}],"extra":["DEBUG"],"missing":["TOKEN"]}
```

## 测试

```sh
python -B -m unittest discover -s tests -v
```

测试套件仅使用 Python 标准库和临时文件。
