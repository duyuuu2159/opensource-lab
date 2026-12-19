# loglens

[English](README.md) | [简体中文](README.zh-CN.md)

按 `level` 汇总 JSON Lines 日志的零依赖 Python CLI。
它仅使用 Python 标准库，并支持 Python 3.10 或更高版本。

## 不安装即可运行

从此项目目录运行：

```console
python -m loglens path/to/app.jsonl
python -m loglens --level error path/to/app.jsonl
python -m loglens - < path/to/app.jsonl
```

使用 `-` 作为路径可从标准输入读取。level 匹配不区分大小写。
没有字符串 `level` 字段的有效 JSON 值会计入 `unknown`。
格式错误的 JSON Lines 会被跳过并计入 `invalid_json`，即使启用了 `--level` 过滤器也是如此。`total` 统计过滤器选中的有效记录（未设置过滤器时统计所有有效记录）。输出是稳定的、带缩进且键已排序的 JSON。

输入文件不存在或不可读时，loglens 会向 stderr 打印错误，并以状态 2 退出。

## 测试

```console
python -B -m unittest discover -s tests -v
```