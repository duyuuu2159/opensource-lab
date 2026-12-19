# cronoscope

[English](README.md) | [简体中文](README.zh-CN.md)

离线的五字段 cron 表达式校验、解释和下次运行时间推算工具，仅依赖标准库。它不会安排任务或执行命令，也不会发起网络请求。

## 用法

```sh
python -B -m cronoscope validate "*/15 9-17 * * MON-FRI"
python -B -m cronoscope explain "0 0 1 JAN *"
python -B -m cronoscope next "0 9 * * *" --from 2025-01-01T10:00 --count 3 --timezone +08:00
```

`next` 将 `--from` 视为 `--timezone` 指定固定偏移下的本地墙上时钟分钟（默认 `+08:00`）。结果严格晚于该分钟，并按所请求的固定偏移返回。固定偏移范围为 `-12:00` 至 `+14:00`；IANA 时区名称和 DST 规则不在本工具范围内。

## Cron 方言与限制

字段依次为 `minute hour day-of-month month day-of-week`。数值范围分别为 0-59、0-23、1-31、1-12 和 0-7。支持语法包括 `*`、列表、范围、步长（`*/n`、`a-b/n`、`a/n`）、月份名称 `JAN`-`DEC` 和星期名称 `SUN`-`SAT`（不区分大小写）。星期字段中的 `7` 规范化为 `0`（星期日）。范围不可回绕；步长必须介于 1 与该字段的 max-min 之间。

当 day-of-month 和 day-of-week 都受限（两者都不以 `*` 开头）时，采用经典 OR 语义：任一字段匹配即选中该日期。否则两个字段都必须匹配。这与传统 Vixie cron 行为一致；其他实现可能不同。推算会在有限范围内搜索（默认五年）；若范围内出现次数不足，则返回错误。不会预先枚举很大的范围。

## 退出状态

成功时为 `0`；cron 语法、时区、时间戳、次数、搜索范围或 CLI 参数无效时为 `2`。诊断信息写入 stderr；成功时的 JSON 写入 stdout。

## 测试

```sh
python -B -m unittest discover -s tests -v
```

Python 3.10+；运行时无依赖。采用 MIT 协议；参见 `LICENSE`。
