# json-diff-cli

[English](README.md) | [简体中文](README.zh-CN.md)

递归比较 JSON 值，并输出确定性的 JSON Pointer 路径。输入文件从不修改。

## 运行

```powershell
python -m json_diff_cli before.json after.json
```

文档相等时退出状态为 `0`，发现差异时为 `1`，输入错误时为 `2`。新增和删除的值在缺失一侧使用 `null`；`change` 字段用来区分缺失与 JSON null 值。

## 测试

```powershell
python -m unittest discover -s tests -v
```

Python 3.10+；仅使用标准库。采用仓库 MIT 许可。