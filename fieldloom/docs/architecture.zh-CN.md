# Fieldloom 架构

[English](architecture.md) | [简体中文](architecture.zh-CN.md)

Fieldloom 将 JSON 配方转换为确定性的 RGB 像素、SVG 路径，或同时生成两者。本文介绍数据流、数值计算方式与可复现性保证。

## 数据流

1. `recipe.normalize_recipe` 应用默认值，拒绝未知键与非有限数值，并验证标量场、向量流、色彩映射、海报和 PNG 设置。
2. `fields.evaluate_field` 在归一化的像素中心采样标量场。`fields.flow_vector` 与 `trace_streamline` 使用中点 RK2 积分追踪向量场，遇到越出单位边界的步进即停止。
3. `color.normalize_values` 通过插值百分位裁剪将数值归一化，并映射到具名或自定义色带。`space=linear` 先按 sRGB 传递函数解码再插值；`space=srgb` 直接对通道字节插值。
4. `canvas.render_raster` 将 RGB 元组写入 `Raster`；`encode_png` 输出 RGB8 PNG 数据块，每行滤波字节为零，IDAT 使用 zlib 压缩并带 CRC32 校验。`render_svg_poster` 只输出背景矩形和路径元素。
5. `fieldloom.__main__` 先在内存中渲染全部产物，再创建输出目录。所有验证与渲染成功后，才写入 PNG 字节和 UTF-8 SVG 文本。

## 确定性

- fBm 使用显式的 64 位整数混合函数，而非 Python 带随机化行为的 `hash()`。
- SVG 流线起点使用局部 `random.Random(seed)` 实例，保持全局随机状态不变。
- PNG 不包含时间戳或附加元数据。在相同字节输入、配方、选项与 Python 实现下，生成内容逐字节一致。
- JSON 清单按键排序并使用稳定缩进。清单中的文件路径采用命令所指定输出目录的路径表示。

## 边界与资源用量

Fieldloom 无网络访问，不执行配方中的文本，也不依赖第三方包。它定位为轻量的生成艺术引擎，而非浏览器、色彩管理套件或安全隔离边界。数据验证限制画布尺寸与场集合大小；大画布仍会按像素数占用内存。

## 画廊产物

`docs/gallery/` 下的 PNG 和 SVG 来自仓库中五份示例配方。在 Fieldloom 项目根目录运行以下命令即可重新生成：

```sh
for recipe in aurora-ripples ember-metaballs forest-voronoi neon-currents tide-swirl; do
  python -B -m fieldloom render "examples/$recipe.json" --output docs/gallery
done
```

五份配方支持重复渲染。每次调用都将本次生成的 PNG/SVG 文件逐个原子写入 `docs/gallery/`。项目 README 使用这些产物展示预览。
