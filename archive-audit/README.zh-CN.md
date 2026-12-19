# archive-audit

[English](README.md) | [简体中文](README.zh-CN.md)

只读的 ZIP、TAR 和 TAR.GZ 元数据审计器。它会列出成员路径、类型、未压缩大小、格式可提供时的压缩大小，以及压缩比。它绝不解压或执行归档成员。

## 运行

```sh
python -B -m archive_audit archive.zip
python -B -m archive_audit archive.tar.gz --max-ratio 100
```

无问题报告的退出状态为 `0`，存在任一可疑成员时为 `1`，归档缺失、不受支持或已损坏时为 `2`。可疑标记包括绝对路径、`..` 路径穿越、Windows 驱动器路径、ZIP 符号链接、TAR 符号链接/硬链接、可疑链接目标，以及高于 `--max-ratio`（默认值 `100`）的压缩比。TAR 成员在成员层级上未压缩，因此其压缩比报告为 `1.0`；外层 gzip 数据流不会分摊到单个成员。

JSON 输出稳定，且不含成员数据。归档路径仅使用标准库的 `zipfile` 和 `tarfile` 模块进行检查。

## 测试

```sh
python -B -m unittest discover -s tests -v
```

Python 3.10+，运行时无第三方依赖。采用 MIT 协议；参见 `LICENSE`。
