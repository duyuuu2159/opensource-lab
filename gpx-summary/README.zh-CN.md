# gpx-summary

[English](README.md) | [简体中文](README.zh-CN.md)

用于离线汇总 GPX 1.1 轨迹点。仅使用 Python 标准库，不执行网络请求，也不会打开被引用的文档。

## 用法

```sh
python -B -m gpx_summary track.gpx
python -B -m gpx_summary - < track.gpx
```

此工具会校验 XML，并读取 `trk`、`trkseg` 和 `trkpt` 元素。它接受 GPX 1.1 命名空间以及无命名空间的 GPX 测试数据；拒绝 GPX 1.0。DOCTYPE 和 ENTITY 声明会被拒绝。

## 报告字段

- 轨迹数、轨迹段数、全部轨迹点数、坐标有效点数、无效坐标数、无效时间数，以及没有可用海拔的点数。
- `distance_meters`：每个轨迹段**内部**连续有效坐标点之间的大圆 Haversine 距离之和。地球半径为 6371008.8 m。不会跨轨迹段、轨迹或无效点边界累加距离。
- `ascent_m` / `descent_m`：每个轨迹段内，连续的有效坐标且海拔可用的点之间，正向和负向海拔差之和；缺失或非有限海拔会跳过并计数。
- `duration_seconds`：整个文档中有效的 UTC/带偏移 `time` 值的最大值减最小值；有效时间戳少于两个时为 `0.0`。不带时区的时间戳和非 ISO 字符串会作为无效时间拒绝。
- `warnings`：跳过无效坐标的非致命提示。有效 GPX 中没有轨迹元素时，退出码为 `2`。

退出状态：成功分析 GPX 轨迹时为 `0`；文件不可读、XML 或 GPX 无效、缺少轨迹或 CLI 用法错误时为 `2`。输出为稳定的 JSON。

## 测试

```sh
python -B -m unittest discover -s tests -v
```

Python 3.10+；采用 MIT 协议，详见 `LICENSE`。
