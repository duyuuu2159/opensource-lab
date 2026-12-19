# dedupe-scout

[English](README.md) | [简体中文](README.zh-CN.md)

通过 SHA-256 查找相同文件，并输出确定性的 JSON 报告。该工具只读取文件；绝不删除或移动文件。

## 运行

```powershell
python -m dedupe_scout C:\data --min-size 1
```

`--min-size` 的单位是字节。每个结果包含哈希值、文件大小，以及相对于扫描目录的路径。

## 测试

```powershell
python -m unittest discover -s tests -v
```

Python 3.10+；仅使用标准库。采用仓库 MIT 协议。
