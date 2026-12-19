# glyphguard

[English](README.md) | [简体中文](README.zh-CN.md)

一款针对文本、URL 和域名中的视觉混淆字符及不可见字符的离线启发式筛查工具。它不执行 DNS 查询或 HTTP 请求，也不会执行输入内容。

## 安装与运行

需要 Python 3.10 或更新版本。运行时代码仅使用标准库。

```sh
# Inspect literal text (no shell expansion required; this example uses ASCII escapes via Python)
python -B -m glyphguard "hello world"

# Inspect a UTF-8 text file, or read bytes from standard input
python -B -m glyphguard --file ./message.txt
python -B -m glyphguard --file - < ./message.txt
python -B -m glyphguard - < ./message.txt

# Validate and screen an IDNA hostname or an http(s) URL
python -B -m glyphguard --domain "xn--exmple-cua.com"
python -B -m glyphguard --url "https://xn--exmple-cua.com/path"

# Optional editable installation and console entry point
python -m pip install --editable .
glyphguard "hello world"
```

JSON 是默认且唯一的报告格式。受支持的模块调用方式为 `python -B -m glyphguard`；使用 `python -B -m glyphguard --help` 查看完整选项列表。

## 退出状态

| 代码 | 含义 |
|---|---|
| `0` | 所选输入中没有发现项。 |
| `1` | 至少发现一项；JSON 报告写入标准输出。 |
| `2` | 输入不可读、UTF-8 无效、域名/URL 无效或 CLI 参数无效。若错误发生在输入处理期间，JSON 错误对象会写入标准错误；参数错误由 argparse 输出自身的诊断信息。 |

互斥的输入选择器包括位置参数 `TEXT`、`--file PATH`、`--domain NAME` 和 `--url URL`。标准输入使用 `-` 或 `--file -`。除发现项中的 token 外，输出不会包含文件内容；只有发现项字段会包含输入片段。UTF-8 错误以及域名/URL 诊断不会回显源文本。

## 检测规则

- **`homoglyph`**：一个小型、明确列出的西里尔字母和希腊字母集合，这些字母在外形上类似拉丁字母。例如，西里尔字母 `а е о р с у х і ј` 类似 `a e o p c y x i j`；希腊字母 `Α Β Ε Η Ι Κ Μ Ν Ο Ρ Τ Χ` 类似对应的大写拉丁字母。也包括对应的大写西里尔字母。此集合**并不完整**。
- **`mixed_script`**：类单词 token 中同时包含拉丁字母与西里尔字母或希腊字母。单词字符包括 Unicode 字母、数字、组合标记或下划线；token 内的零宽格式字符不会将其拆开。此规则不会报告拉丁字母与中日韩文字混合的文本，也不会报告纯西里尔文或纯希腊文。
- **`zero_width`**：U+200B、U+200C、U+200D、U+2060 和 U+FEFF。在某些书写系统中，ZWNJ/ZWJ 可有正当用途，请结合上下文检查匹配项。
- **`bidi_control`**：U+202A 至 U+202E，以及 U+2066 至 U+2069。这些字符在双向文本中可能有正当用途；发现项用于提示进一步检查。
- **`fullwidth_ascii`**：U+FF01 至 U+FF5E，通过减去 U+00FEE0 映射到对应的 ASCII 字符。
- **`non_ascii_digit`**：非 ASCII 的 Unicode 十进制数字（`Nd`）。全角数字会同时由 `fullwidth_ascii` 和 `non_ascii_digit` 报告；规则有意重叠。
- **`punycode`**：以 `xn--` 开头的 ASCII 标签会使用标准库 `idna` 编码器在本地解码，解码后的拼写会写入 `decoded` 和 `explanation`。不会发起网络请求。普通文本中的无效 Punycode 会作为可疑内容报告；`--domain` 或 URL 主机名中的无效 Punycode 会作为无效输入拒绝。

## 报告结构与位置

```json
{
  "tool": "glyphguard",
  "version": "1.0.0",
  "source": "text",
  "summary": {
    "characters": 1,
    "lines": 1,
    "findings": 1,
    "suspicious": true,
    "by_code": {
      "bidi_control": 0, "fullwidth_ascii": 0, "homoglyph": 1,
      "mixed_script": 0, "non_ascii_digit": 0, "punycode": 0, "zero_width": 0
    }
  },
  "findings": [
    {
      "code": "homoglyph", "line": 1, "column": 1, "offset": 0,
      "token": "\u0430", "codepoint": "U+0430",
      "explanation": "Cyrillic character ... resembles Latin 'a' ...",
      "decoded": null
    }
  ]
}
```

每个发现项都包含稳定字段 `code`、`line`、`column`、`offset`、`token`、`codepoint`、`explanation` 和 `decoded`。`offset` 是 Unicode 码点中的 0 起始偏移；`line` 和 `column` 从 1 开始，按码点计数（而非字节、显示单元或字素簇）。对于混合书写系统发现项，`token` 是整个类单词 token，`codepoint` 是遇到的首个西里尔/希腊字母。对于字符发现项，`token` 是该单个字符，`codepoint` 标识它。除可解码的 Punycode 标签外，`decoded` 均为 `null`。报告使用 ASCII 安全的 JSON 转义、UTF-8 输出，并按顺序排列发现项和键。

LF、CRLF 和单独的 CR 都会开始新行。制表符计为一列。此扫描器不会规范化文本（NFC/NFKC），不会超出明确规则扩展兼容变体，也不会标记所有混合书写系统句子。它是**启发式筛查工具**，并非恶意意图的证明，也不是完整的 Unicode 易混淆字符目录。

`--domain` 会校验标签、IDNA/Punycode 编码、标签长度（1–63）、ASCII 总长度（253）、连字符、空白和控制字符。`--url` 接受主机名有效的 `http`/`https` URL，可带端口、路径、查询和片段；它只做校验，不会抓取内容。国际化主机名通过 IDNA 编码器校验；精心构造的标签仍可能违反更高层的 IDNA 配置文件策略。报告无发现不代表安全无虞。

## 只读行为与限制

文件和标准输入会整体读入内存；此工具不会写入、编辑、重命名或执行这些内容。超大输入也会整体载入内存，不采用流式处理。Punycode 解码使用 Python 内置编码器，其较旧的 Unicode/IDNA 2003 行为可能与浏览器中的 IDNA 2008 或 UTS #46 不同。混合书写系统检测仅覆盖拉丁、西里尔和希腊文字。未列出的易混淆字母、基于字体的仿冒及非字符码点需要另行检查。

## 测试

```sh
python -B -m unittest discover -s tests -v
```

测试套件至少包含 15 项单元测试，覆盖两类同形字、混合书写系统、零宽字符与双向控制字符、全角 ASCII 与非 ASCII 数字、本地 Punycode 解码、正常英文和中文文本、位置、JSON 字段、CLI 退出状态、格式错误输入以及文件只读处理。

## 许可证

MIT。详见 `LICENSE`。
