<img src="./docs/duyu-cover.webp" width="100%" alt="拼豆图纸">

# TileLoom · 格织

[English](README.md)　·　**[先试用](#start-here)**　·　[项目目录](https://github.com/duyuuu2159/duyuuu2159/blob/main/PROJECTS.zh-CN.md)

在合集的 **kits/tileloom/** 目录中运行下文命令。

Python 3.10+ · 唯一运行依赖 Pillow · MIT

**把一张图变成能照着做、能按色备料的手工图纸。** 适合十字绣、拼豆、像素画和马赛克。导入 PNG 或 JPEG 后，每个有料的格子都有高对比度字母，黑白打印也能辨认。全程在本地运行，无需登录、上传或启动服务器。

![原创灯塔《低潮》：图纸总览、材料清单及第一页的实际打印效果](examples/guide.png)

**《低潮》Low Tide** · 原创 54 × 72 格 · 12 色 · 3,568 个实格 · [原图](examples/low-tide.png) · [总览](examples/low-tide/overview.svg) · [第一张图纸](examples/low-tide/chart-001.svg) · [用量表](examples/low-tide/materials.csv)

<a name="start-here"></a>

## 先试用

**不用安装：** 下载源码后用浏览器打开 [examples/low-tide/print.html](examples/low-tide/print.html)。一个文件就包含整本图纸。用 **Find** 高亮某一色，**Go to** 跳页，**Download SVG** 下载单张矢量图。屏幕高亮不会改变打印或下载内容。

**换成自己的图：** 在仓库根目录、Python 环境中执行：

```sh
python -m pip install .
tileloom examples/low-tide.png --width 54 --colors 12 --tile 27 36 --title "Low Tide" -o out
```

命令行会显示 `54 × 72 格 | 已填 3568 格 | 12 色 | 4 张图纸 + 总览`，下一行是打印书路径。打开 `out/print.html` 即可。默认使用简体中文；需要英文时加 `--language en`。每次导出都要指定一个**尚不存在的目录**。也可用 `python -m tileloom` 代替 `tileloom`。

在 Windows 上把结果重定向到文件时，摘要和路径沿用终端的输出编码（例如 GBK）。如果该编码无法表示中文或路径，程序会将这两行一起改用 UTF-8 写入。

| 目标 | 命令 |
|---|---|
| 照片减色，保留渐变质感 | `tileloom coast.jpg --width 90 --colors 16 --dither -o coast` |
| 像素图放进一块豆板 | `tileloom flower.png --width 29 --height 29 --tile 29 29 --pixelated -o board` |
| 仅使用手头的材料颜色 | `tileloom leaf.png --palette 142F46 287979 FFF1CA --paper letter -o leaf` |
| 透明底铺白，输出省墨符号版 | `tileloom badge.png --matte FFFFFF --mono -o badge` |

### 打印与拼接

1. 选择与导出时一致的纸张（默认 A4），纵向、**实际大小 / 100%**，关闭浏览器页眉和页脚。需要 PDF 可在打印窗口选择另存为 PDF。
2. 试打一页，测量底部 **20 毫米**校准尺。图纸每格设计为 5 毫米，不代表打印机实际缩放比例或成品尺寸；总览不按实物比例。
3. 从左上角开始，四周格号为**全图从 1 开始的坐标**。每十格加粗，29 格豆板跨页时仍保持对齐。
4. 从左到右、从上到下拼接，不重叠。没有字母的格子留空，白色材料也会标字母。总览为全图用量，各页底部只统计该页。

### 参数

| 参数 | 含义 |
|---|---|
| `--width N`、`--height N` | 指定一边按比例缩放；同时指定则等比放入外框，四舍取整到整格。均省略时长边最多 60 格，不放大小图。 |
| `--colors N` | 自动配色上限，1–24，默认 12。少色通常能减少零散针脚。 |
| `--palette RRGGBB …` | 与自动配色互斥。按顺序指定不重复的六位 RGB 色值；带 # 时请加引号。未用到的色号不列出，后续字母不前移。 |
| `--alpha N` | 透明度低于阈值留空，达到阈值按实色处理。范围 1–255，默认 128。 |
| `--matte RRGGBB` | 与透明度阈值互斥。把采样后的每格合成到指定底色上。 |
| `--pixelated` | 最近邻采样，适合像素画；默认盒式平均。 |
| `--dither` | 整张图先做蛇形 Floyd–Steinberg 误差扩散，再分页；透明空格不传递误差。 |
| `--tile 宽 高` | 每张图纸格数。A4 默认 30 × 40，Letter 默认 30 × 36。宽最多 32，高分别最多 40、36。 |
| `--paper a4\|letter`、`--mono` | 选择纸型；省墨模式不填充符号格，总览保留彩色。 |
| `--language zh-CN\|en` | 命令行摘要、打印书、图纸和用量表的语言，默认简体中文。 |
| `--title 标题`、`-o 目录` | 最多 32 个可打印字符，默认 Untitled。输出为新目录，默认 tileloom-out。 |

## Python 接口

```python
from tileloom import convert, paginate, write_bundle

pattern = convert("examples/low-tide.png", width=54, colors=12)
print(pattern.width, pattern.height, pattern.total)  # 54 72 3568
for swatch in pattern.palette:
    print(swatch.symbol, swatch.color, swatch.count)

plan = paginate(pattern, paper="letter", tile=(27, 36))
print(plan.pages[0].counts)
write_bundle(pattern, "letter-copy", title="低潮", paper="letter", tile=plan.tile)
```

`convert` 也接受 Pillow 图像对象。先应用 EXIF 方向，再按比例采样；RGBA 使用预乘透明度缩放，透明空格不计入自动选色。按加权中位切分并迭代优化颜色中心，自动色号先按用量、再按 RGB 排序。**先减色，再分页**，换豆板尺寸不会改变备料清单。

`write_bundle` 的 `locale` 默认为 `"zh-CN"`；设置为 `"en"` 可生成英文打印书和 SVG 标签。

每套图纸含离线单文件 `print.html`、矢量 `overview.svg` 和 `chart-NNN.svg`、每格一个 RGBA 像素的 `preview.png`、`materials.csv` 和 [pattern.json](examples/low-tide/pattern.json)。中文用量表使用带 BOM 的 UTF-8 和中文列名，便于在 Windows 表格软件中直接查看；选择英文时仍输出英文列名。在 `tileloom.pattern/v1` 中，每行字符串中的一个字母对应一格，不用易混的 I、O，点号表示空格。页面 `x`、`y` 是从 **0** 开始的数据偏移，纸面页码从 **1** 开始。导出物不嵌入原始图片及其元数据。

**适用范围：** 静态 PNG/JPEG，最多 3,600 万像素，图纸单边最多 300 格、最多 256 张。全透明结果需要降低透明度阈值或设置底色。RGB 仅供比色参考，不是品牌绣线色号，也不是色彩管理结果或耗线长度。采购前请对照实物。

## 开发

```sh
python -m pip install -e .
python -m unittest discover -s tests -v
python examples/draw_tide.py
```

最后一条命令重绘原创示例 PNG。用快速开始里的命令即可在新目录重新生成整本图纸。打印检查和打包流程见 [CONTRIBUTING.md](CONTRIBUTING.md)。

代码及原创样例均按 [MIT](LICENSE) 授权。

---

接着逛　·　[LoomLogic](https://github.com/duyuuu2159/duyu-offline/tree/main/apps/loomlogic) — 织带谜题
