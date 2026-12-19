# markdown-toc

[English](README.md) | [简体中文](README.zh-CN.md)

从 Markdown ATX 标题生成确定性的 GitHub 风格目录。会忽略围栏代码块；支持 Unicode 标题和重复 slug。

## 运行

```sh
python -B -m markdown_toc README.md
python -B -m markdown_toc README.md --output README-with-toc.md
python -B -m markdown_toc README.md --replace
```

默认模式只打印 TOC，不修改源文件。`--output` 写出完整的带注释副本；`--replace` 写回源文件。标记为 `<!-- toc:start -->` 和 `<!-- toc:end -->`；标记不存在时，更新模式会追加一对标记。

## 测试

```sh
python -B -m unittest discover -s tests -v
```

Python 3.10+；仅使用标准库。采用仓库 MIT 许可。