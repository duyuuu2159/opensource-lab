# ics-sanity

[English](README.md) | [简体中文](README.zh-CN.md)

用于 iCalendar（RFC 5545）`.ics` 文档的离线结构检查工具。仅使用 Python 标准库（3.10+）构建，不获取 URL、不展开重复规则，也不修改输入文件。

## 用法

```sh
python -B -m ics_sanity calendar.ics
python -B -m ics_sanity - < calendar.ics
python -B -m ics_sanity calendar.ics --max-line-octets 75
```

默认输入是 stdin（`-`）。输出为确定性的 UTF-8 JSON，顶层包含 `source`、`events`、`findings` 和 `summary`。退出状态：`0` 表示无问题，`1` 表示存在 findings，`2` 表示输入不可读/无法解码或选项无效。

## 检查项

- **反折叠**：识别 CRLF、LF 和单独的 CR。以一个空格或制表符开头的物理行会续接前一个逻辑行；移除该行首空白，再在检查前追加剩余内容。孤立的续行会报告为 `orphan_continuation`。
- **内容行**：每个逻辑行都必须使用 `NAME[;PARAMS]:VALUE`；缺少冒号或名称无效时报告 `malformed_line`。带引号的参数值可以包含冒号和分号。
- **组件**：使用栈配对 BEGIN/END。报告 `mismatched_end`、`unmatched_end`、`unclosed_component`、`invalid_root_component`、`nested_calendar` 和 `multiple_calendars`。`VCALENDAR` 必须是唯一的顶层包装组件。
- **日历属性**：`VERSION` 必须正好是 `2.0`，并且必须存在非空的 `PRODID`（报告为 `missing_property` 或 `invalid_property`）。
- **VEVENT 字段**：每个 VEVENT 都需要非空的 `UID`、`DTSTAMP` 和 `DTSTART`。报告中的事件摘要包含原始的 `uid`、`dtstart` 和 `dtend` 值（或 null）。
- **日期和时间**：`DTSTART` 和 `DTEND` 接受基本的 `YYYYMMDD` 或 `YYYYMMDDTHHMMSS[Z]` 形式，并按真实日历日期/时间进行校验。如果两者都存在，`DTEND` 必须晚于 `DTSTART`（`dtend_not_after_dtstart`）。DATE 与 DATE-TIME 混用会产生 `mixed_datetime_types`；UTC `Z` 与浮动 DATE-TIME 混用会产生 `incomparable_timezone_forms`。不会查询时区数据库。
- **RRULE 基础检查**：每个 `RRULE` 都需要 `FREQ`，其值必须是 SECONDLY/MINUTELY/HOURLY/DAILY/WEEKLY/MONTHLY/YEARLY 之一。`COUNT` 与 `UNTIL` 互斥；`COUNT` 必须是正整数。违规会产生 `invalid_rrule`、`rrule_count_until_conflict` 或 `invalid_rrule_count`。不会展开规则。
- **行长度**：展开后的逻辑内容行若超过 `--max-line-octets`（默认 75 个 UTF-8 字节），会发出 `line_too_long` warning。

## 报告结构

`findings` 条目包含 `code`、`severity`（`error` 或 `warning`）、`line`（反折叠后物理起始行，1-based）、`component`、`detail` 以及 `property` 或 `expected` 等相关额外字段。`summary` 包含 `total`、`errors`、`warnings`、`events`、`components` 和 `by_code`。Findings 按 line、code、component、property 和 detail 排序。

## 范围与限制

这是专注于结构的检查器，不是完整的 RFC 5545 验证器。它不会校验 DTSTAMP 值或 TZID/VTIMEZONE 规则，不解析时区 ID，不解析每一种属性参数，也不会展开重复规则或重复例外。未知的组件/属性名称会被保留，而不会被拒绝。报告可能包含事件日期和 UID 作为元数据；处理不受信任的日历时，应考虑这些字段的敏感性。

## 测试

```sh
python -B -m unittest discover -s tests -v
```

采用 MIT 许可；参见 `LICENSE`。