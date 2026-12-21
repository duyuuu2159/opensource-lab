# OpenSourceLab 项目导航

OpenSourceLab 是一个 **35 个离线优先 Python CLI** 的单仓库。所有工具都不需要第三方运行时依赖，输入文件只读处理，输出可脚本化；每个目录都有独立的 `pyproject.toml`、双语 README 与测试。

## 按场景选择

### 数据与格式

| 项目 | 适合做什么 |
| --- | --- |
| [csv-sanity](../csv-sanity/README.zh-CN.md) | 在导入前检查 CSV 表头、列数与坏行。 |
| [csv-to-jsonl](../csv-to-jsonl/README.zh-CN.md) | 把 CSV 稳定转换成 JSON Lines。 |
| [json-diff-cli](../json-diff-cli/README.zh-CN.md) | 用 JSON Pointer 定位两个 JSON 的结构差异。 |
| [json-flatten](../json-flatten/README.zh-CN.md) | 将 JSON 叶节点展开成可管道处理的记录。 |
| [sqlite-snapshot](../sqlite-snapshot/README.zh-CN.md) | 只读导出 SQLite 表、列、索引和外键元数据。 |

### 质量、发布与安全

| 项目 | 适合做什么 |
| --- | --- |
| [archive-audit](../archive-audit/README.zh-CN.md) | 在解包前检查 ZIP/TAR 路径穿越、软链接与压缩炸弹风险。 |
| [env-audit](../env-audit/README.zh-CN.md) | 对照 `.env` 模板检查键名，绝不回显变量值。 |
| [glyphguard](../glyphguard/README.zh-CN.md) | 识别同形字符、双向控制符、零宽字符与可疑 URL。 |
| [hashledger](../hashledger/README.zh-CN.md) | 创建并验证 SHA-256 清单，适合发布物验收。 |
| [log-redact](../log-redact/README.zh-CN.md) | 在共享日志前遮盖令牌、凭证和敏感键值。 |
| [pyproject-audit](../pyproject-audit/README.zh-CN.md) | 检查 Python 元数据、入口模块与依赖声明是否一致。 |
| [release-notes](../release-notes/README.zh-CN.md) | 从 Conventional Commit 标题生成可审阅的发布说明。 |
| [semver-tool](../semver-tool/README.zh-CN.md) | 解析、比较、排序和递增 SemVer。 |

### Web、文档与内容

| 项目 | 适合做什么 |
| --- | --- |
| [contrast-check](../contrast-check/README.zh-CN.md) | 计算 WCAG 对比度并找出调色板风险。 |
| [html-sanity](../html-sanity/README.zh-CN.md) | 检查 HTML 结构、基础可访问性与链接卫生。 |
| [markdown-toc](../markdown-toc/README.zh-CN.md) | 生成能处理重复标题的 Markdown 目录。 |
| [mdlink-audit](../mdlink-audit/README.zh-CN.md) | 离线检查 Markdown 本地链接是否断裂。 |
| [openapi-ref](../openapi-ref/README.zh-CN.md) | 检查 OpenAPI 3.x 本地 `$ref` 与常见操作定义。 |
| [srt-sanity](../srt-sanity/README.zh-CN.md) | 检查字幕时码、顺序、重叠和字符速率。 |
| [textstat](../textstat/README.zh-CN.md) | 统计 Unicode 文本、词频与 CJK 连续词。 |

### 时间、网络与轨迹

| 项目 | 适合做什么 |
| --- | --- |
| [cronoscope](../cronoscope/README.zh-CN.md) | 解释五字段 cron 并离线推算触发时间。 |
| [gpx-summary](../gpx-summary/README.zh-CN.md) | 统计 GPX 距离、爬升、下降和时长。 |
| [ics-sanity](../ics-sanity/README.zh-CN.md) | 检查 iCalendar 字段、时区与 RRULE 基础规则。 |
| [netrange](../netrange/README.zh-CN.md) | 计算 IPv4/IPv6 CIDR 网段、地址范围与掩码。 |
| [timebox-report](../timebox-report/README.zh-CN.md) | 按项目和日期汇总 CSV 工时，识别重叠记录。 |
| [urlcanon](../urlcanon/README.zh-CN.md) | 规范化 URL、移除跟踪参数并输出稳定 JSON。 |

### 文件、目录与工程效率

| 项目 | 适合做什么 |
| --- | --- |
| [dedupe-scout](../dedupe-scout/README.zh-CN.md) | 按 SHA-256 找重复文件，只报告不删除。 |
| [dirindex](../dirindex/README.zh-CN.md) | 生成稳定、可审阅的文件索引。 |
| [eml-audit](../eml-audit/README.zh-CN.md) | 检查邮件头与附件元数据，不输出正文。 |
| [fieldloom](../fieldloom/README.zh-CN.md) | 用可复现数学场生成 PNG 与 SVG 艺术海报。 |
| [har-lens](../har-lens/README.zh-CN.md) | 汇总 HAR 请求性能并去除敏感参数。 |
| [ini-sanity](../ini-sanity/README.zh-CN.md) | 检查 INI 节、选项、重复项与语法。 |
| [loglens](../loglens/README.zh-CN.md) | 汇总 JSON Lines 日志的级别、服务和时间范围。 |
| [pathlint](../pathlint/README.zh-CN.md) | 扫描相对路径中的跨平台命名风险。 |
| [rename-plan](../rename-plan/README.zh-CN.md) | 预览批量改名和冲突，不改动文件。 |

## 三条常用流水线

```powershell
# 提交前：格式、链接与元数据
python -m mdlink_audit README.zh-CN.md
python -m pyproject_audit .

# 发布前：构建后验收
python -m hashledger create . --output manifest.json
python -m archive_audit dist/*.whl

# 事故复盘：日志和网络数据先脱敏再汇总
python -m log_redact incident.log
python -m har_lens capture.har --json
```

## 质量门槛

```powershell
# 全仓回归：35 个项目、全部离线测试
python -B scripts/test_all.py

# 单项目回归
Set-Location .\fieldloom
python -B -m unittest discover -s tests -v
```

测试通过是合并前的最低门槛；任何新增 CLI 都应同时补充英文/中文文档、错误退出码测试和至少一个真实输入示例。
