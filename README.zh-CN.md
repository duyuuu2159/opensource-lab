# OpenSourceLab

[English](README.md) | [简体中文](README.zh-CN.md)

包含 35 个独立 Python 命令行工具的开源单仓库。运行代码仅使用 Python 标准库；每个项目都带有独立软件包、文档、测试与 MIT 协议文件。

## 重点项目：Fieldloom

[Fieldloom](fieldloom/README.zh-CN.md) 将可复现的 JSON 配方转为 RGB PNG 生成艺术图像与独立 SVG 流线海报。浏览[项目画廊](fieldloom/README.md#gallery)和[示例配方](fieldloom/examples/)，即可开始创作。

## 项目导航

需要按场景挑选工具时，先看[中文项目导航](docs/PROJECTS.zh-CN.md)；其中包含实用流水线、质量门槛和全部项目的可点击说明。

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

运行全仓测试需要 Python 3.11 或更新版本；各项目在自己的 `pyproject.toml` 中声明最低 Python 版本。运行时均无第三方依赖。

## 运行全部测试

在 OpenSourceLab 仓库根目录执行：

```powershell
python -B scripts/test_all.py
```

运行单个项目的测试时，先进入该项目目录，再执行：

```powershell
python -B -m unittest discover -s tests -v
```

各项目 README 记录命令、输入输出格式与支持边界。每次 push 和 pull request 都会由 GitHub Actions 测试 Python 3.11 至 3.14。提交补丁前可阅读[贡献指南](CONTRIBUTING.zh-CN.md)。

## 文档语言

每个项目都有英文 `README.md` 和简体中文 `README.zh-CN.md`，页面顶部提供语言切换。两个版本中的命令名、参数、JSON 键名、示例数值与退出码保持一致。

## 开源协议

采用 MIT 协议，详见 [LICENSE](LICENSE)。
