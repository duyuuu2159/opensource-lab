# contrast-check

离线 WCAG 2.x 色彩对比度检查器。纯 Python 标准库，零依赖；读取本地参数或调色板文件，不访问网络、不写文件。

## 安装与运行

需要 Python 3.9+。在项目目录中直接运行，无需安装：

```sh
python -m contrast_check ratio "#1f2937" "#ffffff"
python -m contrast_check matrix "#000000" "#ffffff" "#767676" "#777777"
python -m contrast_check matrix --file colors.txt
```

安装为本地命令（会生成 wheel，使用构建依赖）：`python -m pip install .`，之后用 `contrast-check` 替代 `python -m contrast_check`。离线环境用 `python -m unittest discover -s tests -v` 直接测试源码。

## 输入与计算

- 颜色仅接受 `#RGB` 或 `#RRGGBB`（字母大小写均可）。`#aBc` 展开为 `#aabbcc`；省略 `#`、前后空格、颜色名、alpha、`rgb()` 语法均视为无效。
- 每个 sRGB 通道除以 255；不大于 `0.04045` 时除以 `12.92`，其余按 `((c + 0.055) / 1.055) ** 2.4` 线性化。
- 相对亮度 `L = 0.2126*R + 0.7152*G + 0.0722*B`；对比度 `(max(L1, L2) + 0.05) / (min(L1, L2) + 0.05)`，范围 1 到 21。
- 所有阈值对**未舍入**的 ratio 使用 `>=`。JSON 保留完整浮点精度，只比较展示层才自行舍入；例如 `#777777` 对 `#ffffff` 为 4.4781，未达到 4.5。
- 算法基于 [WCAG 2.1 相对亮度和对比度定义](https://www.w3.org/TR/WCAG21/#dfn-relative-luminance) 与 [WCAG 2.2 对比度最小值](https://www.w3.org/TR/WCAG22/#contrast-minimum)。本工具不分析字号、字体粗细、抗锯齿、透明叠色或实际页面结构，也不声称自动证明合规。

| `passes` 键 | 要求 |
| --- | --- |
| `aa_normal` | ratio >= 4.5 |
| `aa_large` | ratio >= 3 |
| `aaa_normal` | ratio >= 7 |
| `aaa_large` | ratio >= 4.5 |
| `ui_non_text` | ratio >= 3，仅做数值比较 |

## 子命令与稳定 JSON

### `ratio FG BG`

计算前景 `FG` 在背景 `BG` 上的对比度。顺序只影响输出中的 `foreground` / `background` 标签，ratio 相同。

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

两种输入二选一，不能混用。选择 COLOR 参数时，每个位置传一个颜色；`--file` 可与颜色参数放在子命令后的任意位置。

文件为 UTF-8（可带 BOM）。每行一个颜色，行首/行尾空白忽略；空行忽略；**第一个非空白字符为分号 `;` 的行是注释**。`#` 永远作为十六进制颜色开头，不是行注释；行内注释也不支持。例如 `#abc` 是颜色，`; #abc` 是注释，`#fff ; 主色` 因带额外文本而无效。注释与空白行不占颜色名额。

先规范化、去重，再按 RGB 数值排序（等价于小写六位十六进制字符串排序）。对所有不同的无序颜色对只算一次，每对以排序靠前的颜色为 `foreground`，另一个为 `background`。因此 N 个不同颜色恰有 `N*(N-1)/2` 个 `pairs`；相同颜色不产生对，也不是对角线矩阵。

输出顶层字段（顺序固定，2 空格缩进，ASCII 转义，末尾换行）：

- `colors`：去重排序后的标准小写 `#rrggbb` 数组，也是最高/最低组合平局时的决定顺序。
- `pairs`：全部无序对的报告数组，每项字段和 `ratio` 输出相同。
- `highest_contrast` / `lowest_contrast`：对比度最高/最低的组合对象，平局取 `pairs` 中最早的一个。
- `aa_normal_pass_count`：`pairs` 中 `passes.aa_normal` 为 true 的对数（不是颜色数）。
- `near_pairs`：`ratio < 1.25` 的完整报告对象数组，保持 `pairs` 顺序。

**近色对是启发式**：对比度衡量亮度分离，不衡量色相、饱和度、色觉可辨性或实际图形尺寸。1.25 只是筛出视觉上低亮差的候选，不是 WCAG 门槛或可访问性结论。例如纯黑对 `#2e2e2e` 的 ratio 为 1.5464，不列入近色对，却不代表满足任何文本标准。

```sh
python -m contrast_check matrix "#000000" "#2e2e2e" "#e4e4e4" "#ffffff"
```

## 错误与退出码

| 退出码 | 含义 |
| --- | --- |
| `0` | 成功，stdout 为完整 JSON |
| `2` | 参数、颜色或调色板输入错误，stderr 给出原因，stdout 为空 |

无效颜色、未知或缺失的子命令/参数、同时给 `--file` 与 COLORS、文件不可读/非 UTF-8、文件某行无效、去重后少于 2 个不同颜色，均以退出码 2 结束。CLI 错误诊断行格式为 `contrast-check: error: ...`；文件行错误带路径与从 1 开始的行号。Python 直接调用核心函数时，输入错误抛出 `ContrastCheckError` 子类（`InvalidColorError` 或 `PaletteError`，均为 `ValueError` 子类）。

```sh
python -m contrast_check ratio "#12345" "#ffffff"; echo $?  # 2
python -m contrast_check matrix "#AbC" "#aabbcc"; echo $?   # 2，去重后仅一色
```

## 作为库调用

```python
from contrast_check import build_matrix, contrast_report, contrast_ratio

assert contrast_ratio("#000000", "#FFFFFF") == 21.0
assert contrast_report("#777777", "#ffffff")["passes"]["aa_normal"] is False
result = build_matrix(["#000", "#2E2E2E", "#e4e4e4", "#fff"])
assert len(result["pairs"]) == 6
```

`parse_color` 返回 `(r, g, b)` 整数三元组；`relative_luminance` / `contrast_ratio` 也接受 0..255 的 RGB 三元组（布尔值不当作通道）。`wcag_passes` 只接收 ratio；`read_palette` 返回三元组列表；`render_json` 输出稳定末尾换行的文本。

## 测试与许可证

测试位于 `tests/`，用标准库 `unittest`，覆盖解析、亮度、极值、各阈值边界、无效输入、矩阵去重/排序/对称、CLI 退出码与 stderr；测试只读输入并用临时文件检查调色板。

MIT，见 [LICENSE](LICENSE)。
