# contrast-check

[English](README.md) | [简体中文](README.zh-CN.md)

离线 WCAG 2.x 色彩对比度检查器。仅使用 Python 标准库，零依赖；读取本地参数或调色板文件，不发起网络请求，也不写入文件。

## 安装与运行

需要 Python 3.9+。在项目目录中直接运行，无需安装：

```sh
python -m contrast_check ratio "#1f2937" "#ffffff"
python -m contrast_check matrix "#000000" "#ffffff" "#767676" "#777777"
python -m contrast_check matrix --file colors.txt
```

安装为本地命令（会生成 wheel，并使用构建依赖）：运行 `python -m pip install .`；之后可用 `contrast-check` 替代 `python -m contrast_check`。离线环境中，可直接运行 `python -m unittest discover -s tests -v` 测试源码。

## 输入与计算

- 颜色仅接受 `#RGB` 或 `#RRGGBB`（字母大小写均可）。`#aBc` 会展开为 `#aabbcc`；省略 `#`、前后空格、颜色名称、alpha 值和 `rgb()` 语法均视为无效。
- 每个 sRGB 通道除以 255；数值不大于 `0.04045` 时再除以 `12.92`；否则使用 `((c + 0.055) / 1.055) ** 2.4` 进行线性化。
- 相对亮度为 `L = 0.2126*R + 0.7152*G + 0.0722*B`；对比度为 `(max(L1, L2) + 0.05) / (min(L1, L2) + 0.05)`，范围为 1 到 21。
- 所有阈值均对**未舍入**的 ratio 使用 `>=` 比较。JSON 保留完整浮点精度；如需展示可自行舍入。例如，`#777777` 与 `#ffffff` 的 ratio 为 4.4781，低于 4.5。
- 算法依据 [WCAG 2.1 相对亮度和对比度定义](https://www.w3.org/TR/WCAG21/#dfn-relative-luminance) 与 [WCAG 2.2 对比度最小值](https://www.w3.org/TR/WCAG22/#contrast-minimum)。本工具不分析字号、字体粗细、抗锯齿、透明度叠加或实际页面结构，也不声称能够自动证明符合性。

| `passes` 键 | 要求 |
| --- | --- |
| `aa_normal` | ratio >= 4.5 |
| `aa_large` | ratio >= 3 |
| `aaa_normal` | ratio >= 7 |
| `aaa_large` | ratio >= 4.5 |
| `ui_non_text` | ratio >= 3，仅作数值比较 |

## 子命令与稳定 JSON

### `ratio FG BG`

计算前景 `FG` 在背景 `BG` 上的对比度。参数顺序只会影响输出中的 `foreground` / `background` 标签；ratio 不变。

```json
{
  "foreground": "#777777",
  "background": "#ffffff",
  "ratio": 4.478089453577214,
  "passes": {
    "aa_normal": false,
    "aa_large": true,
    "aaa_normal": false,
    "aaa_large": false,
    "ui_non_text": true
  }
}
```

### `matrix COLORS...` 与 `matrix --file PATH`

两种输入模式必须二选一，不能混用。选择颜色参数时，每个参数传入一个颜色。`--file` 可放在子命令后的任意位置。

文件采用 UTF-8 编码（可带 BOM）。每行一个颜色；忽略行首和行尾空白，并跳过空行。**第一个非空白字符为分号 `;` 的行是注释。** `#` 始终表示十六进制颜色开头，不作为整行注释标记；不支持行内注释。例如，`#abc` 是颜色，`; #abc` 是注释，`#fff ; primary` 因含有额外文本而无效。注释行和空白行不计入颜色数量。

先规范化颜色并去重，再按 RGB 数值排序（等价于按小写六位十六进制字符串排序）。每个不同的无序颜色对只计算一次；排序靠前的颜色作为 `foreground`，另一个作为 `background`。因此 N 个不同颜色恰有 `N*(N-1)/2` 个 `pairs`；相同颜色不会生成颜色对，这不是对角矩阵。

顶层输出字段（顺序固定、缩进 2 个空格、ASCII 转义、末尾换行）：

- `colors`：去重并排序后的标准小写 `#rrggbb` 数组；最高/最低组合出现平局时也按此顺序裁定。
- `pairs`：全部无序颜色对的报告数组，每项字段与 `ratio` 输出相同。
- `highest_contrast` / `lowest_contrast`：对比度最高/最低的组合对象；平局时取 `pairs` 中最靠前的一项。
- `aa_normal_pass_count`：`pairs` 中 `passes.aa_normal` 为 true 的颜色对数量（不是颜色数量）。
- `near_pairs`：所有 `ratio < 1.25` 的完整报告对象，顺序与 `pairs` 相同。

**近色对判断是启发式**：对比度衡量亮度差异，不衡量色相、饱和度、色觉可辨性或实际图形尺寸。1.25 仅用于筛选视觉亮度差较低的候选项，不是 WCAG 阈值，也不是无障碍结论。例如，纯黑与 `#2e2e2e` 的 ratio 为 1.5464，不会列入近色对；但这不代表它符合任何文本标准。

```sh
python -m contrast_check matrix "#000000" "#2e2e2e" "#e4e4e4" "#ffffff"
```

## 错误与退出码

| 退出码 | 含义 |
| --- | --- |
| `0` | 成功；stdout 含完整 JSON |
| `2` | 参数、颜色或调色板输入无效；stderr 给出原因，stdout 为空 |

颜色无效、子命令/参数未知或缺失、同时提供 `--file` 与 COLORS、文件不可读或不是 UTF-8、文件行内容无效、去重后不同颜色少于 2 个，均以退出码 2 结束。CLI 诊断行格式为 `contrast-check: error: ...`；文件行错误会附带路径和从 1 开始的行号。通过 Python 直接调用核心函数时，输入错误会抛出 `ContrastCheckError` 子类（`InvalidColorError` 或 `PaletteError`），二者均为 `ValueError` 子类。

```sh
python -m contrast_check ratio "#12345" "#ffffff"; echo $?  # 2
python -m contrast_check matrix "#AbC" "#aabbcc"; echo $?   # 2, only one color after deduplication
```

## 作为库调用

```python
from contrast_check import build_matrix, contrast_report, contrast_ratio

assert contrast_ratio("#000000", "#FFFFFF") == 21.0
assert contrast_report("#777777", "#ffffff")["passes"]["aa_normal"] is False
result = build_matrix(["#000", "#2E2E2E", "#e4e4e4", "#fff"])
assert len(result["pairs"]) == 6
```

`parse_color` 返回整数 `(r, g, b)` 三元组；`relative_luminance` / `contrast_ratio` 也接受 0..255 范围的 RGB 三元组（布尔值不视为通道）。`wcag_passes` 只接受 ratio；`read_palette` 返回三元组列表；`render_json` 返回末尾带换行的稳定文本。

## 测试与许可证

测试位于 `tests/`，使用标准库 `unittest`，覆盖解析、亮度、极值、各阈值边界、无效输入、矩阵去重/排序/对称性、CLI 退出码与 stderr；测试使用只读输入，并以临时文件检查调色板。

MIT；参见 [LICENSE](LICENSE)。
