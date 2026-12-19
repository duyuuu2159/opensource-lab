# srt-sanity

[English](README.md) | [简体中文](README.zh-CN.md)

用于离线检查 UTF-8 SubRip（`.srt`）字幕文件结构的 lint 工具，仅使用 Python 标准库。它不会修改输入、渲染媒体或访问网络。

## 用法

```sh
python -B -m srt_sanity subtitles.srt
python -B -m srt_sanity --check-cps --cps-limit 25 subtitles.srt
python -B -m srt_sanity - < subtitles.srt
```

输入采用 UTF-8，可带 BOM。支持 CRLF、LF 和 CR 换行。字幕块以空行分隔：第一行为数字字幕序号，第二行为 `HH:MM:SS,mmm --> HH:MM:SS,mmm` 时间码，其余各行为字幕文本。

## 检查项与 JSON

报告包含 `source`、已解析的 `cues`（字段为 `index`、`start`、`end`、`duration_ms`、`text`）、`findings` 和计数汇总 `summary`。每条 finding 包含 `code`、`severity`、`line`、可选的 `cue_index` 以及 `detail`。

- `missing_index`、`index_not_sequential`（预期序号为 1、2、3、……）、`missing_timecode`、`malformed_timecode`、`end_not_after_start`。
- `overlapping_cues`：当某条字幕开始时间早于前一条字幕的结束时间时发出 warning。
- `empty_text`：字幕不含任何非空白文本。
- 启用 `--check-cps` 后，当 `characters / (duration_ms / 1000)` 大于或等于 `--cps-limit`（默认 25）时，会发出 `cps_exceeded` warning。`characters` 统计文本行中的 Unicode 码点，不含换行分隔符；该数值是启发式指标，不代表版面或阅读舒适度判断。

退出状态：无 finding 时为 `0`；存在一个或多个 finding 时为 `1`；输入不可读、UTF-8 无效、选项无效，或 stdin 包含非 UTF-8 数据时为 `2`。输出为确定性的 JSON，使用 UTF-8 文本并以换行符结束。

## 限制

这是语法/结构检查器，并非完整的 SubRip/SSA 渲染器。它不校验字体标签、类 HTML 标记、样式、字幕块中间的 BOM 或音频同步。字幕序号预期从 1 开始递增；间隔和重复序号都会被报告。

## 测试

```sh
python -B -m unittest discover -s tests -v
```

Python 3.10+，采用 MIT 协议；详见 `LICENSE`。