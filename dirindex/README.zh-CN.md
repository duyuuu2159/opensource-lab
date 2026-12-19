# dirindex

[English](README.md) | [简体中文](README.zh-CN.md)

创建确定性的 JSON 清单，记录每个普通文件的相对路径、字节大小和 SHA-256 摘要。跳过 `.git`、`__pycache__` 和符号链接。

## 运行

```powershell
python -m dirindex C:\project
python -m dirindex C:\project --output manifest.json
```

如果输出路径位于已索引目录内，该路径会从其自身清单中排除。

## 测试

```powershell
python -m unittest discover -s tests -v
```

Python 3.10+；仅使用标准库。采用仓库 MIT 协议。
