# timebox-report

[English](README.md) | [简体中文](README.zh-CN.md)

按项目和本地日期汇总 CSV 工时记录。必需列为 `start`、`end` 和 `project`；时间戳使用 ISO 8601。输入以只读方式处理，不访问网络，也不使用系统时区数据库。

## 运行

```sh
python -B -m timebox_report hours.csv --timezone +08:00
```

不带时区的 start/end 时间对使用所选固定偏移量（默认 `+08:00`）。一行中若只有一个端点带时区，会被报告为无效。带时区的时间戳会转换为所选偏移量，再用于日期分组。跨越午夜的时间段会按日期拆分。重叠行会被报告并返回退出码 `1`；格式错误的行也返回 `1`；输入/表头错误返回 `2`。对于包含大量时间段的大型报告，程序使用扫描线活动集合进行两两重叠检查。

## 测试

```sh
python -B -m unittest discover -s tests -v
```

Python 3.10+；仅使用标准库。采用仓库的 MIT 协议授权。