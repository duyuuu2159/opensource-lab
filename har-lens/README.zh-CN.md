# har-lens

[English](README.md) | [简体中文](README.zh-CN.md)

针对浏览器 HAR 1.2 抓包文件的离线隐私保护性能汇总工具。仅使用 Python 标准库，不会抓取 URL；输出中不包含标头、Cookie、POST 正文、响应内容、查询参数值、片段或凭据。

## 用法

```sh
python -B -m har_lens capture.har
python -B -m har_lens capture.har --top 5 --include-query-names
python -B -m har_lens --slowest 3 - < capture.har
```

`--top N`（别名 `--slowest N`）限制最慢请求列表的条数；默认值为 10。`--include-query-names` 会将排序后的查询参数名称加入已净化 URL，但绝不包含参数值。输出 URL 大致缩减为 `scheme://host[:port]/path`：实际实现输出 `scheme://host/path`，不含凭据、端口、查询参数值或片段，IPv6 主机使用方括号括起。输入无效时退出码为 2，且不会输出部分 JSON。

## 汇总字段

- `entries`：请求数量
- `methods`：按大写 HTTP 方法统计的数量
- `status_categories`：success（2xx）、redirect（3xx）、client_error（4xx）、server_error（5xx）、informational（1xx）、other
- `hosts`：按已净化主机名统计的数量
- `duration_ms`：使用顺序统计量之间的线性插值计算 p50 和 p95（Hyndman-Fan type 7）；没有条目时为 null
- `transfer_size_bytes`：`_transferSize` 之和；若 `_transferSize` 缺失或为 null，则回退使用 `response.bodySize`
- `failed_status_count`：状态为 0（请求被阻止/失败）或 >= 400 的数量
- `top_requests`：按耗时降序列出最慢请求；耗时相同时按输入索引排序。每项包含条目索引、耗时、方法、状态、传输大小、主机和已净化 URL

HAR 输入必须是有效的 UTF-8 JSON（可带 BOM），顶层包含 `log` 对象、值为 `"1.2"` 的 `version`、数组 `pages`、数组 `entries`，并具有有效的请求/响应字段。重复 JSON 键以及 NaN/Infinity 会被拒绝。不解析时间戳，也不会发出网络请求。

## 测试

```sh
python -B -m unittest discover -s tests -v
```

Python 3.10+；运行时无依赖。采用 MIT 协议；详见 `LICENSE`。
