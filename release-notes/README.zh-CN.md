# release-notes

[English](README.md) | [简体中文](README.zh-CN.md)

根据纯文本 Conventional Commit subject，或包含 `subject`/可选 `hash` 对象的 JSON 数组，生成确定性的发布说明。本程序不运行 Git、不执行输入，也不使用网络。

## 运行

```sh
python -B -m release_notes commits.txt --version 1.2.0
python -B -m release_notes commits.json --format json
cat commits.txt | python -B -m release_notes -
```

识别的类型：`feat`、`fix`、`docs`、`perf`、`refactor`、`test` 和 `chore`；未知类型会归入 Other。在冒号前的 `!` 表示破坏性变更。其它文本会作为 Other 条目保留。

## 测试

```sh
python -B -m unittest discover -s tests -v
```

Python 3.10+；仅使用标准库。依据仓库 MIT 许可证授权。
