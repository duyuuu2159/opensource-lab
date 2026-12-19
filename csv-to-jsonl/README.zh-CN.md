# csv-to-jsonl

[English](README.md) | [简体中文](README.zh-CN.md)

将 UTF-8 CSV 文件转换为 JSON Lines（每个数据行对应一个 JSON 对象）。在输出任何内容或替换所选目标之前，会先完整解析并校验整个 CSV。

## 用法

```sh
python -m csv_to_jsonl input.csv
python -m csv_to_jsonl input.csv --delimiter '|'
python -m csv_to_jsonl - --output records.jsonl < input.csv
python -m csv_to_jsonl input.csv --output records.jsonl
```

第一个非空记录作为表头。表头名称和字段顺序均原样保留。表头名称为空或仅含空白、名称重复、CSV 格式错误，以及字段数量不同的记录，都会产生带行号的错误并以退出状态 `2` 结束。跳过空物理行。接受 UTF-8 BOM。按照 CSV 定义，CSV 值均保持为字符串；JSON 输出保留 Unicode，并将嵌入的换行符转义为 JSON 字符串转义序列。

`--output` 以原子方式写入，且不能指向与输入相同的文件。输入无效时，stdout 保持为空，已有输出文件保持不变。未指定 `--output` 时，校验后的 JSONL 写入 stdout。输入文件始终不会被修改。

Python 3.10 或更高版本；运行时仅使用标准库。

## 测试

```sh
python -B -m unittest discover -s tests -v
```

## 许可证

MIT。参见 `LICENSE`。
