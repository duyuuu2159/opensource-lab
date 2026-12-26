<img src="./docs/duyu-cover.webp" width="100%" alt="线性排料">

# Kerfwise · 一维切料与余料复用

[English](README.md)　·　**[先跑一单](#start-here)**　·　[项目目录](https://github.com/duyuuu2159/duyuuu2159/blob/main/PROJECTS.zh-CN.md)

在合集的 **kits/kerfwise/** 目录中运行下文命令。

把现有料条、余料和成品清单交给 Kerfwise，得到按规格分开的逐根排料图、绝对坐标、可打印工单和下一单能读的余料清单。全程在本机运行，无需联网或安装第三方运行库。

![中文工坊订单的等比例料条图](docs/studio.svg)

[中文订单](examples/工坊.json) · [算法说明](docs/model.md) · [MIT](LICENSE)

<a name="start-here"></a>

## 先跑一单

需要 Python 3.10 或更高版本。在项目根目录执行：

```sh
python tools/portable.py
python dist/kerfwise.pyz plan examples/工坊.json --lang zh -o out/studio
python dist/kerfwise.pyz check out/studio --job examples/工坊.json
```

已有 `kerfwise.pyz` 时，跳过第一步，按实际路径运行后两条命令。
构建脚本不会覆盖已有文件。若提示 `FileExistsError`，可用
`python tools/portable.py dist/kerfwise-new.pyz` 另存一份，再把后两条命令中的包路径改为 `dist/kerfwise-new.pyz`。

也可在虚拟环境中
`python -m pip install .`，下文命令即可直接使用 `kerfwise`。
已有 wheel 时可离线安装：
`python -m pip install --no-index --no-deps kerfwise-0.1.0-py3-none-any.whl`。

中文样单用 **3 根料完成 7 件成品**，总投入 3684.5 mm，其中新料 1800 mm；
成品 3099.5 mm、锯缝 19.6 mm、端留 33 mm、可留余料 509.8 mm、废尾 22.6 mm。
打开 `out/studio/sheet.html` 可逐项勾选或打印；勾选不写回文件。
输出目录必须尚不存在，无法完成整单时不会输出半份工单。

| 文件 | 用途 |
|---|---|
| `job.json` | 合并库存后的规范化订单，尺寸存为精确十进制字符串 |
| `plan.json` | 每种规格的求解状态、每根料的步骤和守恒式 |
| `inventory.json` | 未使用的原料，以及达到留存门槛并已分配编号的余料 |
| `atlas.svg` | 所有料条共用比例，不人为加粗锯缝 |
| `sheet.html` | 本地工单，无外部资源或脚本；加 `--lang zh` 输出中文 |

`check 目录` 独立核对库存、数量、规格、起止点、锯缝与逐根守恒，然后重新求解，逐字节比对五份文件。外部核对时提供原始 `--job` 和原先使用的 `--inventory`。请用生成时的版本；一致性不等于来源认证。

## 第二单直接复用

```sh
kerfwise plan examples/gallery.json --lang zh -o out/frames
kerfwise plan examples/gallery-next.json --inventory out/frames/inventory.json --lang zh -o out/labels
kerfwise check out/labels --job examples/gallery-next.json --inventory out/frames/inventory.json
```

第一单的余料 **R-0001** 长 264.8 mm。第二单仅用它排出两件 75 mm 小料，扣除两道 3.2 mm 锯缝，还能留存 108.4 mm，**新料用量为零**。

## 订单字段

复制并修改 [工坊.json](examples/工坊.json)。每单只能选一种 `unit`：`mm` 或 `in`。
`name` 为工单名，`parts` 为成品行，`stock` 为原料行；完全依赖外部库存时可省略原料行。

- 行内 `id` 是编号，`profile` 是严格匹配的规格键，建议同时写入材质、截面和表面处理。不同规格绝不混排。编号在原料、成品两张表中分别唯一，名称均为 1–64 个可打印字符，首尾不带空格。
- `length` 为正长度；`qty` 为 1–10000 的整数。尺寸可写十进制字符串或 JSON 普通数值，整数部分 1–9 位，小数最多 6 位，不接受科学计数法，不悄悄舍入。内部按百万分之一单位做整数运算。
- 原料 `kind` 默认为 `new`，已有余料用 `remnant`。外部库存**追加**到订单原料中，切勿把同一实物重复登记。余料再次使用时仍会按新订单扣端留。
- `trim_start` 与 `trim_end` 为两端全部不可用长度，含端头处理所需锯缝，默认零。剩余量为正且达到 `save_at` 时才贴签留存。
- `kerf` 为每道分离锯缝宽度。最后一件正好到达可用端点时，才免去末次分离锯切；否则必须有完整的锯缝宽度。可用长 20 英寸、锯缝 0.125 英寸时，20 和 19.875 可排，19.95 不可排。工单坐标从原料左端起算。

## 结果是否最优？

按字典序依次最小化：**新料总长度 → 使用的原料总长度 → 使用根数 → 不可回收损耗**。已有长余料可以优先于较短的新料。这不是按采购价格求最省钱方案。

| 状态 | 退出码 | 含义 |
|---|---:|---|
| `optimal` | 0 | 所有规格在本模型下均已证最优 |
| `feasible` | 0 | 工单可行且已核平，未证最优 |
| `infeasible` | 3 | 必要条件失败，或完整搜索已证明无法排下 |
| `undecided` | 4 | 达到上限前未找到完整排法，不能断言无解 |

非法输入或写入失败返回 2，复核失败返回 5。`--json` 输出结构化求解摘要。
各规格按名称排序，共用 `--nodes` 搜索额度，默认 30000，范围 0–500000；零只做必要条件检查和启发式排料。单规格超过 90 件或 256 行匹配原料时不做精确搜索。全单最多 2000 件、合并后原料最多 4096 行，单个输入 JSON 最多 8 MiB。库存超限时请先按规格选取子集。

用 `examples/search.json` 验证区别：`--nodes 0` 时四个启发式方案均失败，状态是未决；默认预算可排满三根 10 英寸料。`examples/no-fit.json` 则因无法容纳完整末道锯缝而确定无解。

本工具仅用于直线一维排料，不处理斜切几何、缺陷、夹持区、公差及纹理，不提供承重、施工、设备操作或安全建议。请自行核对实物与预留，不能把图当作实物尺寸模板。

## 本地运行测试

已安装项目时，在项目根目录运行：

```sh
python -m unittest discover -s tests -v
```

未安装项目时，在项目根目录按系统选择下面一组命令，让 Python 从 `src` 加载本地代码。

**macOS / Linux**

```sh
PYTHONPATH=src python -m unittest discover -s tests -v
```

**Windows PowerShell**（在新窗口中运行，关闭窗口后环境变量设置即失效）

```powershell
$env:PYTHONPATH = "src"
python -m unittest discover -s tests -v
```

测试包括 350 组独立穷举比对及 SVG 图形比例核验。

---

接着逛　·　[OpenSourceLab](https://github.com/duyuuu2159/opensource-lab) — 命令行工具集
