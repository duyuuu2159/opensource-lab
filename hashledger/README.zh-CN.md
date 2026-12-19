# hashledger

[English](README.md) | [简体中文](README.zh-CN.md)

为普通文件创建并验证确定性的 SHA-256 清单。扫描时跳过 `.git`、符号链接和 Windows junction；验证时拒绝路径穿越和链接。除所选清单输出文件外，其他文件均以只读方式处理。

## 运行

```sh
python -B -m hashledger create ./data --output ./data-manifest.json
python -B -m hashledger verify ./data ./data-manifest.json
```

清单路径为相对 POSIX 路径；每条记录包含大小和 SHA-256。若清单输出文件位于扫描根目录内，扫描时会排除该文件本身。验证会输出 `ok`、`changed` 和 `missing` 的计数；存在任意已更改或缺失文件时返回退出状态 `1`，输入无效时返回 `2`。

## 测试

```sh
python -B -m unittest discover -s tests -v
```

Python 3.10+；仅使用标准库。采用仓库的 MIT 协议。
