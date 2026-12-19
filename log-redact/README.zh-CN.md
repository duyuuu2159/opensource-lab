# log-redact

[English](README.md) | [简体中文](README.zh-CN.md)

读取 UTF-8 文本或 JSON，遮盖常见凭据形状的值，同时不改变源文件。程序不会通过网络发送内容，也不会打印匹配到的密钥值。

## 运行

```sh
python -B -m log_redact access.log
cat access.log | python -B -m log_redact -
python -B -m log_redact payload.json --json --output payload.redacted.json
python -B -m log_redact access.log --custom 'ticket=BUG-[0-9]+' --disable jwt
```

内置文本规则覆盖 PEM 私钥块、GitHub token（`ghp_`、`github_pat_`）、AWS access key、Slack token、JWT 形状字符串，以及以 `password`、`secret`、`token`、`api-key`、`authorization` 和相似形式结尾的键/值名称。JSON 模式会递归遮盖敏感属性名称下的值，并扫描其他字符串叶值；对象形状和非字符串标量值保持不变。

`--custom NAME=REGEX` 可添加可重复的正则表达式规则。空匹配规则和重复名称会被拒绝。`--disable RULE` 可关闭一个内置规则，使其不用于文本和 JSON 叶值。`--replacement TEXT` 可更改标记。在 `--output` 模式下，只有完整输入解析并处理完成后才会写出数据；输入路径保持不变。

这是词法脱敏器，不是 shell 或 dotenv 语法解析器。它不会展开变量、解释转义序列或校验凭据。JSON 输出使用排序后的键进行美化打印，便于确定性审查。

## 测试

```sh
python -B -m unittest discover -s tests -v
```

Python 3.10+；运行时代码仅使用标准库。采用 MIT 许可；参见 `LICENSE`。