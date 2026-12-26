# OpenSourceLab

[English](README.md)　·　[35 个标准库工具](#start-here)　·　[作品目录](https://github.com/duyuuu2159/duyuuu2159/blob/main/PROJECTS.zh-CN.md)

48 个 Python 工具，各自保留文档、测试与许可。只用其中一个时，进入它的目录，按说明单独运行即可。

## 13 个专项工具

- [cachelift](kits/cachelift/README.zh-CN.md) — 预览 Windows 开发缓存的跨盘迁移，校验副本并保留回滚选项。
- [captionforge](kits/captionforge/README.zh-CN.md) — 用双锚点校准字幕时间轴，检查阅读速度并导出报告。
- [envledger](kits/envledger/README.zh-CN.md) — 为 CI、问题报告和环境漂移审计生成可复现指纹。
- [faircoil](kits/faircoil/README.zh-CN.md) — 生成公平的多轮分组，减少重复搭档并导出路线卡。
- [kerfwise](kits/kerfwise/README.zh-CN.md) — 规划带锯缝损耗的一维切割，并复用剩料。
- [logweave](kits/logweave/README.zh-CN.md) — 按时钟偏移对齐并合并文本、JSONL 与 gzip 日志。
- [marginmap](kits/marginmap/README.zh-CN.md) — 对照源页校对书籍索引，找出含糊的别名。
- [repometer](kits/repometer/README.zh-CN.md) — 设定 Git 体积预算，并用快照报告解释仓库膨胀来源。
- [ridgeprint](kits/ridgeprint/README.zh-CN.md) — 从 GPX 轨迹制作顾及海拔、按距离裁切的路线海报。
- [sheetstitch](kits/sheetstitch/README.zh-CN.md) — 对账 CSV 与 TSV 表格，并追溯到源数据行。
- [shoalpack](kits/shoalpack/README.zh-CN.md) — 把多个仓库打包为源码合集，生成双语目录和文件校验清单。
- [takeboard](kits/takeboard/README.zh-CN.md) — 现场超时后重排流程，找出最晚且安全的删减点。
- [tileloom](kits/tileloom/README.zh-CN.md) — 将图片转成十字绣或拼豆图表，并估算材料用量。

这 13 个工具的统一测试需要 Python 3.12+、Git 和 Pillow 10.4+（TileLoom）。在根目录运行 **python -B scripts/test_kits.py**。子目录原有工作流不单独运行，见[来源与版本](kits/sources.json)。

## 重点项目：Fieldloom

[Fieldloom](fieldloom/README.zh-CN.md) 将可复现的 JSON 配方转为 RGB PNG 生成艺术图像与独立 SVG 流线海报。浏览[项目画廊](fieldloom/README.md#gallery)和[示例配方](fieldloom/examples/)，即可开始创作。

<a name="start-here"></a>

## 项目列表

| 项目 | 功能 |
|---|---|
| [archive-audit](archive-audit/README.zh-CN.md) | 只读检查 ZIP/TAR 归档元数据，不解包文件。 |
| [contrast-check](contrast-check/README.zh-CN.md) | 计算 WCAG 色彩对比度与调色板两两对比矩阵。 |
| [csv-sanity](csv-sanity/README.zh-CN.md) | 检查 CSV 表头和每行字段数。 |
| [csv-to-jsonl](csv-to-jsonl/README.zh-CN.md) | 验证 CSV 后转换为 JSON Lines。 |
| [cronoscope](cronoscope/README.zh-CN.md) | 离线验证、解释五字段 cron 表达式并推算后续触发时间。 |
| [dedupe-scout](dedupe-scout/README.zh-CN.md) | 按 SHA-256 查找重复文件，只报告不删除。 |
| [dirindex](dirindex/README.zh-CN.md) | 生成顺序稳定的文件清单。 |
| [eml-audit](eml-audit/README.zh-CN.md) | 检查 RFC 5322 邮件头与附件元数据，不输出邮件正文。 |
| [env-audit](env-audit/README.zh-CN.md) | 对照模板检查 .env 键名，不输出变量值。 |
| [fieldloom](fieldloom/README.zh-CN.md) | 用数学场和调色板生成可复现的 RGB PNG 与 SVG 流线海报。 |
| [glyphguard](glyphguard/README.zh-CN.md) | 筛查文本与域名中的同形字符和不可见控制字符。 |
| [gpx-summary](gpx-summary/README.zh-CN.md) | 离线统计 GPX 1.1 轨迹距离、累计爬升与下降以及时长。 |
| [hashledger](hashledger/README.zh-CN.md) | 创建与校验 SHA-256 文件清单。 |
| [har-lens](har-lens/README.zh-CN.md) | 汇总 HAR 1.2 请求性能，不输出捕获的敏感凭证。 |
| [html-sanity](html-sanity/README.zh-CN.md) | 静态检查 HTML 显式标签结构、基础可访问性和链接写法。 |
| [ics-sanity](ics-sanity/README.zh-CN.md) | 离线检查 iCalendar 结构、必选字段、日期与 RRULE 基础规则。 |
| [json-diff-cli](json-diff-cli/README.zh-CN.md) | 用 JSON Pointer 路径展示 JSON 结构差异。 |
| [json-flatten](json-flatten/README.zh-CN.md) | 将 JSON 叶子节点展开为 JSON Pointer 记录。 |
| [ini-sanity](ini-sanity/README.zh-CN.md) | 检查 INI 节、选项与语法。 |
| [loglens](loglens/README.zh-CN.md) | 汇总 JSON Lines 日志。 |
| [log-redact](log-redact/README.zh-CN.md) | 遮盖文本中的常见凭证、令牌与敏感键值。 |
| [mdlink-audit](mdlink-audit/README.zh-CN.md) | 离线检查 Markdown 本地链接目标。 |
| [markdown-toc](markdown-toc/README.zh-CN.md) | 为 Markdown 生成支持重复标题的目录。 |
| [netrange](netrange/README.zh-CN.md) | 离线计算 IPv4/IPv6 CIDR 网段信息。 |
| [openapi-ref](openapi-ref/README.zh-CN.md) | 检查 OpenAPI 3.x 的本地 JSON Pointer 引用和常见操作定义问题。 |
| [pathlint](pathlint/README.zh-CN.md) | 扫描相对路径中的跨平台命名兼容问题。 |
| [pyproject-audit](pyproject-audit/README.zh-CN.md) | 检查 Python 项目元数据、入口模块与依赖声明。 |
| [release-notes](release-notes/README.zh-CN.md) | 从 Conventional Commit 提交标题生成发布说明。 |
| [rename-plan](rename-plan/README.zh-CN.md) | 预览批量改名结果和冲突，不改动文件。 |
| [semver-tool](semver-tool/README.zh-CN.md) | 解析、比较、排序与递增 SemVer 版本号。 |
| [sqlite-snapshot](sqlite-snapshot/README.zh-CN.md) | 只读导出 SQLite 结构元数据。 |
| [srt-sanity](srt-sanity/README.zh-CN.md) | 离线检查 SubRip 字幕序号、时码、时间重叠与文本。 |
| [textstat](textstat/README.zh-CN.md) | 统计 Unicode 文本特征和词频。 |
| [timebox-report](timebox-report/README.zh-CN.md) | 按项目和日期汇总 CSV 工时记录。 |
| [urlcanon](urlcanon/README.zh-CN.md) | 离线规范化 URL 并去除跟踪参数。 |

## 环境要求

运行标准库工具测试需要 Python 3.11 或更新版本；各项目在自己的 `pyproject.toml` 中声明最低 Python 版本。原有 35 个工具只依赖标准库，新增的 13 个工具见上方环境说明。

## 测试 35 个标准库工具

在 OpenSourceLab 仓库根目录执行：

```powershell
python -B scripts/test_all.py
```

运行单个项目的测试时，先进入该项目目录，再执行：

```powershell
python -B -m unittest discover -s tests -v
```

各项目 README 记录命令、输入输出格式与支持边界。这 35 个工具通过 GitHub Actions 测试 Python 3.11 至 3.14。提交补丁前可阅读[贡献指南](CONTRIBUTING.zh-CN.md)。

## 文档语言

每个项目都有英文 `README.md` 和简体中文 `README.zh-CN.md`，页面顶部提供语言切换。两个版本中的命令名、参数、JSON 键名、示例数值与退出码保持一致。

## 开源协议

采用 MIT 协议，详见 [LICENSE](LICENSE)。

---

接着逛　·　[Kerfwise](https://github.com/duyuuu2159/opensource-lab/tree/main/kits/kerfwise) — 线性排料
