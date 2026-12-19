# mdlink-audit

[English](README.md) | [简体中文](README.zh-CN.md)

一个轻量 Python CLI，用于检查 Markdown 行内链接是否指向缺失的本地文件。运行时仅使用 Python 标准库，不发起网络请求。

## 环境要求

- Python 3.10 或更高版本
- 无第三方运行时依赖

## 运行

在此目录中运行：

```console
python -m mdlink_audit README.md
python -m mdlink_audit docs/
```

命令接受一个 `.md` 文件或一个目录。目录扫描会递归检查所有扩展名为 `.md` 的文件（不区分大小写）。输出为 JSON 数组，并按来源/行号/目标的稳定顺序排列。所有检查的本地目标均存在时，退出状态为 `0`；发现损坏的本地目标时为 `1`；命令行或输入参数错误（由 `argparse` 处理）时为 `2`。

项目元数据还提供名为 `mdlink-audit` 的安装后控制台命令。

## 检查内容

扫描器识别 Markdown 行内链接 `[text](target)` 和图片链接 `![alt](target)`。相对目标以 Markdown 文件所在目录为基准解析。检查文件系统前会对 URL 百分号转义进行解码。查询字符串和片段会从文件路径中排除。主机为空或为 `localhost` 的 file URL 会被视为本地路径。

检查器会忽略 `http:`、`https:`、`mailto:`、`tel:`、协议相对 URL（`//host/path`）和纯锚点（`#section`）。它只检查所引用的本地文件系统路径是否存在；不会获取页面、验证锚点、检查 Markdown 渲染结果或检查远程内容。围栏代码块和行内代码片段会被忽略。

## JSON 字段

每条损坏链接记录包含：

- `source`：相对于扫描目录的 Markdown 路径（扫描单个文件时则相对于其父目录）
- `line`：链接起始位置所在行，从 1 开始计数
- `target`：URL 百分号解码前的原始目标文本
- `missing_target`：相对于扫描根目录的规范化路径

示例：

```json
[
  {
    "line": 3,
    "missing_target": "images/missing.png",
    "source": "guide.md",
    "target": "images/missing.png"
  }
 ]
```

## 测试

```console
python -m unittest discover -s tests -v
```
