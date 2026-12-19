# html-sanity

[English](README.md) | [简体中文](README.zh-CN.md)

使用 Python 的 `html.parser` 对 HTML 文档执行离线静态检查。此工具不会执行脚本、抓取链接或修改输入文件。仅使用 Python 标准库（Python 3.10+）。

## 用法

```sh
python -B -m html_sanity page.html
python -B -m html_sanity page.html partial.html
python -B -m html_sanity - < page.html
python -B -m html_sanity < page.html
```

JSON 报告包含 `findings`（每项含 `file`、`code`、`severity`、`message`、`line`、`column`，以及相关的 `tag`/`attribute`/`value`/`expected`）和按严重级别及代码分类的 `summary` 计数。行和列位置根据 `HTMLParser.getpos()` 从 1 开始；列按解析器报告的源偏移计数。文档无问题时退出状态为 `0`；存在发现项时为 `1`；读取错误或用法无效时为 `2`。

## 检查项

- **显式标签匹配**：使用栈跟踪非 void 的起始/结束标签。结束标签没有对应起始标签、结束标签提前闭合，或起始标签未闭合时，会产生 `mismatched_tag` / `unclosed_tag`。void 元素（`area base br col embed hr img input link meta param source track wbr`）不要求结束标签。XML 风格的自闭合语法按显式闭合处理。本工具刻意**不实现完整的 HTML5 树构建器**：不会实现 `p`、`li`、`td`、`tr`、`option` 等元素的隐式闭合规则；请显式写出结束标签。
- **重复 id**：报告重复的 `id` 属性值，并给出首次出现的位置。
- **重复属性**：报告同一标签上的重复属性名；后续检查使用首次出现的属性。
- **图像文本替代**：`<img>` 缺少 `alt` 属性时产生 `img_missing_alt`；空的 `alt=""` 会被接受。
- **文档语言**：`<html>` 必须含非空的 `lang` 属性，否则产生 `html_missing_lang`。
- **标题层级**：标题层级向下跳过超过一级时（例如 h1 跳至 h3），产生 `warning` 级别的 `heading_skip` 发现项。
- **链接**：空 `href` 产生 `empty_href`，`javascript:` href 产生 `javascript_href`，`a`/`area` 元素上的 `href="#"` 产生 `placeholder_href`。这些检查会忽略开头和结尾的 ASCII 空白。

`script` 和 `style` 中的原始文本由 `HTMLParser` 作为 CDATA 处理，因此其中看起来像标记的文本不会被解析为标签。发现项按行、列、代码、标签、属性和详情确定性排序。输出 JSON 使用 ASCII 转义，以保持命令行输出稳定。

## 限制

此检查器是用于编写和 CI 的轻量 lint 工具，并非 HTML 验证器或浏览器解析器。它不检查 CSS、ARIA 完整性、URL 可访问性、图像，也不判断文本替代内容是否有意义。

## 测试

```sh
python -B -m unittest discover -s tests -v
```

采用 MIT 协议；详见 `LICENSE`。
