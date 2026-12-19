# textstat

[English](README.md) | [简体中文](README.zh-CN.md)

统计 Unicode 文本属性，不会修改输入。文件采用 UTF-8，可带 BOM；`-` 表示从标准输入读取。

## 运行

```sh
python -B -m textstat README.md --top 20
python -B -m textstat - < notes.txt
```

单词定义为由 Unicode 字母、数字、组合标记或下划线构成的连续片段，并使用 `casefold()` 进行规范化。汉字按 Unicode 码点范围计数；按此规则，连续的中日韩文字短语算作一个单词。`lines` 使用 Python 的 `splitlines()` 统计，因此文件末尾的换行符不会额外增加一行。

## 测试

```sh
python -B -m unittest discover -s tests -v
```

Python 3.10+；仅使用标准库。采用仓库的 MIT 协议授权。