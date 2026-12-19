# ini-sanity

[English](README.md) | [简体中文](README.zh-CN.md)

`ini-sanity` 是 Python 3.10+ 标准库命令行 INI 文件审计器。它解析 UTF-8 输入（包括 UTF-8 BOM），以稳定 JSON 报告已解析的 section 和 option，并识别重复 section、重复 option、空 section 及无值 option。

## 运行

```console
python -m ini_sanity settings.ini
python -m ini_sanity --allow-no-value settings.ini
python -m ini_sanity --case-sensitive settings.ini
python -m ini_sanity --output report.json settings.ini
cat settings.ini | python -m ini_sanity -
```

没有 findings 时退出状态为 `0`，INI 有效但检测到 findings 时为 `1`，输入、解码、解析或输出错误时为 `2`。源文件以只读方式打开。只有在完整输入解析完成后才写出输出文件，并使用原子替换；源路径从不作为输出目标。

`--allow-no-value` 接受没有分隔符的 option。此类 option 会以 `null` 值保留在报告中，且不会产生 finding。不带此标志时会产生 `no_value` finding。`--case-sensitive` 在检查重复项和生成报告时保留 option 名称的大小写。section 名称始终区分大小写。

## JSON 格式

报告包含 `source` 字符串、按输入顺序排列的 `sections` 数组，以及每个 section 中按输入顺序排列的 `options` 数组；`findings` 数组按源文件行排序。option 值由禁用 interpolation 的 `configparser` 解析；无值 option 的 `value: null`。Finding 对象使用稳定的 `code`、`line`、`message` 字段，以及适用时的 `section`/`option` 字段。

## 开发

运行测试套件：

```console
python -m unittest discover -s tests -v
```

此包没有第三方依赖。