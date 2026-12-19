# Fieldloom

[English](README.md) | [简体中文](README.zh-CN.md)

**Fieldloom** 是一款确定性的离线生成艺术工具包。一个小型 JSON 配方将数学场、颜色渐变以及可选的向量流组合起来；同一配方可生成 RGB PNG、独立 SVG 流线海报，或两者同时生成。

- Python 3.10+；运行时仅使用 Python 标准库。
- 不访问网络，不需要浏览器、图形库、本机扩展或外部素材。
- 对相同输入和 Python 运行时使用稳定种子与整数哈希值噪声，保证渲染结果可复现。
- 配方校验严格：写入输出前会拒绝未知键、数值字段中的布尔值、无效字段类型及非有限数值。

## 作品画廊

下方示例由仓库中的 [`examples/`](examples/) 配方渲染而成。栅格示例为 PNG；海报示例为独立 SVG。

| 配方 | 数学场与调色板 | 预览 |
|---|---|---|
| [`aurora-ripples`](examples/aurora-ripples.json) | 交叠涟漪 · aurora | ![极光涟漪场](docs/gallery/aurora-ripples.png) |
| [`ember-metaballs`](examples/ember-metaballs.json) | 混合元球核心 · ember | ![余烬元球](docs/gallery/ember-metaballs.png) |
| [`forest-voronoi`](examples/forest-voronoi.json) | Voronoi 距离轮廓 · forest | ![森林 Voronoi](docs/gallery/forest-voronoi.png) |
| [`neon-currents`](examples/neon-currents.json) | 带种子的 fBm 颜色场 + curl-noise 流线 · neon | ![霓虹流](docs/gallery/neon-currents.svg) |
| [`tide-swirl`](examples/tide-swirl.json) | 径向色带 + 旋涡流 · ocean | ![潮汐旋涡](docs/gallery/tide-swirl.svg) |

所有预览都是由配方生成的产物。JSON 配方才是事实来源；使用下面的命令重新渲染即可复现输出。

## 快速开始

在 Fieldloom 项目根目录（`OpenSourceLab/fieldloom`）中运行，无需安装：

```sh
python -B -m fieldloom list
python -B -m fieldloom init my-art.json --template ripple
python -B -m fieldloom validate my-art.json
python -B -m fieldloom render my-art.json --output out
```

CLI 提供四个子命令：

- `list` 以 JSON 输出可用的标量场/向量场、调色板、模板和模式。
- `init OUTPUT_JSON [--template NAME] [--force]` 写入格式化的起始配方。除非提供 `--force`，否则会保留已有文件。
- `validate RECIPE_JSON` 校验完整配方，并输出简明 JSON 摘要，不会创建输出文件。
- `render RECIPE_JSON [--output DIR] [--format auto|png|svg|both]` 渲染所需产物并输出 JSON 清单。`auto` 根据配方模式选择：`raster` → PNG，`poster` → SVG，`both` → PNG 和 SVG。

渲染覆盖选项包括 `--scale FLOAT`、`--width N`、`--height N`、`--palette NAME`、`--png-level 0..9` 和 `--seed N`。提供宽度和高度时，会覆盖配方缩放后的尺寸。所有渲染输出都会在写入前准备完毕，因此配方/选项无效时不会留下不完整图像文件。

如需安装可编辑的命令行入口，请在同一个 Fieldloom 项目根目录中运行：

```sh
python -m pip install -e .
fieldloom list
fieldloom render examples/aurora-ripples.json --output out
```

## 配方模型

配方是 JSON，顶层键包括：`name`、`width`、`height`、`mode`、`field`、`color`、`flow`、`poster` 和 `png`。最精简的配方只需提供名称、数学场和颜色选择；其他设置具有经过校验的默认值。

```json
{
  "name": "soft-ripple",
  "width": 960,
  "height": 640,
  "mode": "raster",
  "field": {
    "type": "ripple",
    "sources": [{"x": 0.5, "y": 0.5, "frequency": 12.0}]
  },
  "color": {"palette": "ocean", "space": "linear", "clip": [2, 98]}
}
```

坐标使用 `[0,1]` 归一化范围，原点位于左上角。未指定的成员使用配方默认值；数学场模式会拒绝未知场参数。配方顶层的未知键也会被拒绝。

## 数学场与调色板

标量场会在像素中心采样并生成数值：

- **`metaballs`**：带小型分母 epsilon 的加权反平方影响场。
- **`ripple`**：余弦波求和，可选指数距离衰减。
- **`fbm`**：确定性的二维值噪声，使用显式整数哈希、平滑插值、倍频程数量、增益和疏密度；输出归一化到 `[0,1]`。
- **`voronoi`**：一个点时计算到最近站点的距离；两个或更多站点时计算 `F2 - F1`。
- **`radial`**：围绕中心的同心余弦色带，支持相位和衰减控制。

向量场可用于生成流线海报：

- **`swirl`**：围绕中心、按高斯曲线衰减的圆形流场。
- **`curl_noise`**：对确定性 fBm 势场进行有限差分后得到的垂直梯度。

调色板包括 `ember`、`aurora`、`ocean`、`mono`、`neon`、`forest`、`sunset` 和 `ice`（另有若干精选渐变）。可传入调色板名称或十六进制颜色控制点列表。映射支持在 sRGB 或线性光空间插值、使用插值百分位裁剪进行归一化、反转、应用 gamma，以及循环映射。

## 输出格式

- **PNG**：RGB8、颜色类型 2、每条扫描线的过滤字节为 0、IDAT 使用 zlib 压缩并带 CRC32 块。由标准库生成，不含时间戳或附加元数据。
- **SVG 海报**：独立 XML/SVG，包含背景矩形和确定性的 `<path>` 流线。起点使用本地带种子的 PRNG；不包含脚本、外部 URL、嵌入栅格图或时间戳。

在相同 Python 实现/版本中运行相同配方和选项，即可得到字节完全相同的 PNG 和 SVG 输出。Python 不承诺所有平台或实现之间浮点数学运算的位级结果完全相同。

## 限制与适用范围

Fieldloom 是精简的生成艺术与学习工具，不是照片编辑器、完整色彩管理流水线、矢量图形编辑器或安全边界。栅格渲染会在内存中保留采样后的标量网格与 RGB 像素；画布尺寸较大时会占用大量内存和时间。画布最大尺寸为 8192×8192，流线/步数受校验规则限制。SVG 流线是简单的中点积分曲线，并裁剪在归一化单位正方形内。它没有 GUI、动画时间线、GPU 后端、网络访问、字体/文本绘制，也不支持 PNG alpha 通道。

## 测试

```sh
python -B -m unittest discover -s tests -v
```

集成测试套件会通过子进程启动真实的 `python -m fieldloom` CLI，检查 PNG 块 CRC 和解压后扫描线尺寸，使用 `xml.etree.ElementTree` 解析 SVG，比对重复渲染结果，并验证无效配方不会产生不完整输出。

## 许可

MIT；见 [`LICENSE`](LICENSE)。