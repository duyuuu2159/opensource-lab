# urlcanon

[English](README.md) | [简体中文](README.zh-CN.md)

离线 URL 规范化与隐私清洗。纯 Python 标准库实现，运行时零依赖；不发任何网络请求，不解析 DNS，不读写输入以外的文件。

## 安装与运行

Python >= 3.9。源码树内直接运行，无需安装：

```sh
python -m urlcanon 'HTTPS://Example.COM:443/a?b=2&a=1#top'
```

或本地安装后使用同名命令 `urlcanon`（构建后端 setuptools 仅在构建时需要）：

```sh
python -m pip install .
urlcanon --version
```

## 规范化规则

| 项 | 规则 |
| --- | --- |
| scheme | 转为小写。接受任何符合 `[A-Za-z][A-Za-z0-9+.-]*` 的 scheme。 |
| host | 按文本转为小写；IPv6 必须带方括号，通过解析校验后保留内部原始写法并整体转为小写；不做 IDNA、不删除末尾点，也不做 DNS。 |
| 默认端口 | 仅省略 `http:80`、`https:443`；`0080`、`0443` 等等价数字写法也会匹配。其他端口保留并规范为十进制（`08443` → `8443`）。scheme 大小写不影响判断。 |
| 空端口 | `http://example.com:/` 中的空端口数值视为未指定，输出时不带冒号。 |
| 路径 | 空路径规范为 `/`；路径中的字母大小写、`%HH` 和点段保持原样，不删除尾斜杠。 |
| userinfo | 默认从输出中移除，`had_credentials` 为 `true`；`--keep-userinfo` 原样保留（包括密码）。没有 `@` 时该字段为 `false`。 |
| fragment | 一律移除（包括空 fragment `#`），`had_fragment` 为 `true`。fragment 中第二个 `#` 属于 fragment 内容。 |
| query | 按解码后的 key 稳定升序排序（使用 Python Unicode 码点顺序）；同一个 key 的多次出现保持原始顺序。参数保留原始拼写，值不改写。 |
| 空 query 字段 | `?`、末尾的 `&` 和空段不计入 `query_count`，也不加入 `removed_params`；若所有字段都被剥离且没有保留字段，输出不带 `?`。 |

### 追踪参数

默认移除以下 key 并记入 `removed_params`：

- 前缀 `utm_`（小写；匹配 `utm_source`、`utm_medium`、`utm_campaign`、`utm_term`、`utm_content`、`utm_id` 以及任何其他 `utm_*`）；
- 精确匹配 `fbclid`、`gclid`、`mc_eid`、`mc_cid`、`ref`。

`--keep-tracking` 关闭上述默认剥离。`--strip PARAM` 会额外剥离指定 key，可重复使用。`--keep PARAM` 是例外名单，可重复使用，且优先级最高：无论与 `--strip`、默认追踪名单或 `--keep-tracking` 如何组合，均以 `--keep` 为准。

比较前会先解码 key：`%75tm_source` 与 `utm_source` 视为同一个 key；`ref=` 与 `ref` 都会命中；`?a=1%26ref%3D2` 中 `a` 的值不算作独立 key。匹配区分大小写，因此 `Ref`、`UTM_Source` 不会命中默认名单（需要时使用 `--strip`）；`+` 解码为空格。**相同匹配规则也作用于手动提供给 `--strip`/`--keep` 的值**，所以包含空格的 key 应写作 `--strip 'my param'`，不要写 `%20`。

## 输出

普通模式输出 JSON 数组，每个输入对应一个对象（即使只有一个输入）。字段顺序固定；输入无效时不输出任何结果。输出紧凑，采用 ASCII 转义（非 ASCII 字符写为 `\uXXXX`），每行一个对象：

```json
[
{"input_index":0,"normalized_url":"https://example.com/a?a=1&b=2","removed_params":["utm_source"],"had_credentials":false,"had_fragment":true,"changed":true,"query_count":2}
]
```

| 字段 | 类型 | 含义 |
| --- | --- | --- |
| `input_index` | int | 输入序号，从 0 开始；`--batch` 使用输入记录序号，`--file` 使用行号减一。 |
| `normalized_url` | string | 规范化后的 URL，不含 fragment。 |
| `removed_params` | string[] | 被剥离参数的 key（解码后），按其在原 query 中出现的顺序排列；同一 key 出现多次则逐次记录。仅报告 key，不报告值；被移除的 userinfo 永不报告。 |
| `had_credentials` | bool | 输入 authority 中是否含有 `@`。即使使用 `--keep-userinfo`，也仍为 `true`。 |
| `had_fragment` | bool | 输入是否含有 `#`（空 fragment 也计入）。 |
| `changed` | bool | `normalized_url !=` 原始输入字符串（逐字符比较，包括是否带 fragment）。 |
| `query_count` | int | 输出 URL 中保留的 query 参数个数（按出现次数计）。 |

单个结果对象可以直接用作一行 `--batch` 输入。

## 输入模式

三种模式互斥，必须且只能选一种；混用或未提供模式时退出码为 2。

```sh
# 1. Positional arguments: one or more URLs; a URL starting with '-' cannot be used as a positional argument, so use --file/stdin or separate it with --
python -m urlcanon 'https://EXAMPLE.com:443/?b=2&utm_source=x&a=1#f' 'http://Example.org'

# 2. File: UTF-8, one URL per line; trailing LF or CRLF is removed and all other characters are kept as-is; the file is opened read-only and is not modified
python -m urlcanon --file urls.txt --strip session --keep ref

# 3. stdin: one URL per line ('-' positional argument or --file -)
printf 'https://a.example/x?utm_campaign=c\nhttps://b.example/\n' | python -m urlcanon -
```

注意：普通模式下使用 `--file -` 时，stdin 仍按逐行纯文本 URL 读取，不是 JSON。空行是无效 URL（退出码 2）。文件末尾没有换行符时，最后一行同样会被处理。

### `--batch`：逐行 JSON（JSON Lines，stdin `-` 或 `--file PATH`）

- 每行是一个 UTF-8 JSON 对象，固定结构为 `{"url": "<absolute URL>"}`。只接受该字段；多余字段、缺少字段、非对象、非字符串 `url` 或非 JSON 文本均为无效输入。
- 每行以换行分隔，不允许 JSON 跨行；空行无效。解析前会去除 CRLF 行尾。
- 按输入顺序逐行规范化；`input_index` 是从 0 开始的行序号（即行号减一）。空输入产生空输出，退出码为 0。
- 普通模式的每个输出对象都可作为输入行复用，只需保留 `url` 字段（下面用 Python 标准库取出该字段，不依赖 jq）：

```sh
python -m urlcanon --batch - <<'EOF'
{"url":"https://EXAMPLE.com:443/p?b=2&a=1&utm_source=x#frag"}
{"url":"https://example.com/clean"}
EOF
```

输出为每行一个结果对象（无外层数组），字段与普通模式相同。

## 选项汇总

| 选项 | 说明 |
| --- | --- |
| `--keep-userinfo` | 保留 userinfo。 |
| `--keep-tracking` | 保留默认追踪参数（`utm_*`、`fbclid`、`gclid`、`mc_eid`、`mc_cid`、`ref`）。 |
| `--strip PARAM` | 额外剥离指定 key，可重复。 |
| `--keep PARAM` | 例外保留指定 key，可重复，优先级最高。 |
| `--file PATH` | 逐行读取文件；`-` 表示 stdin。 |
| `--batch` | 将输入行视为 JSON 记录而非纯 URL；必须配合 `-` 或 `--file`。 |
| `-` | 在位置参数中单独出现时，表示从 stdin 逐行读取 URL。 |
| `--version` / `-h` | 版本 / 帮助，退出码为 0。 |
| `--` | 选项结束符；之后的位置参数一律作为 URL。 |

## 无效输入与退出码

| 退出码 | 含义 |
| --- | --- |
| 0 | 全部成功，结果已写入 stdout。 |
| 2 | URL 无效、JSON 记录无效、选项值为空/无效，或输入模式用法错误。 |
| 1 | 操作系统 I/O 失败（文件无法打开、读写失败等）。 |

整批采用原子处理：任一输入无效则退出码为 2，stdout 不写入任何字节。错误只报告行号/序号和原因，不回显 URL（避免凭据进入日志）。前面已成功的输入也不会产生不完整 JSON。

以下情况视为无效：空字符串；没有 scheme；scheme 不符合 `[A-Za-z][A-Za-z0-9+.-]*`；缺少 `//`（例如 `mailto:`、`http:example.com`）；host 为空；userinfo 中出现第二个未编码的 `@`（按最后一个 `@` 切分，之前的 `@` 均属于 userinfo）；host 含非法字符或 `%`；端口非数字或大于 65535；IPv6 缺少右方括号、地址无效或 zone 非法；path/query/fragment/userinfo 中的 `%` 后未跟两个十六进制位；URL 含空白、ASCII 控制字符、DEL、非 ASCII 空白（包括全角空格），或 `< > " { } | \ ^` 和反引号中的任意字符。path/query/fragment 中允许非 ASCII 字母等 Unicode 字符，输出时会转义。

不检查：scheme 与 host 的语义是否匹配、域名是否存在或属于公网、路径穿越、host 长度上限。

## 作为库使用

```python
from urlcanon import InvalidURLError, normalize_url, normalize_urls, result_to_json

result = normalize_url('https://user:pw@EXAMPLE.com:443/p?b=2&utm_source=x&a=1#top', input_index=0)
# {'input_index': 0, 'normalized_url': 'https://example.com/p?a=1&b=2', 'removed_params': ['utm_source'],
#  'had_credentials': True, 'had_fragment': True, 'changed': True, 'query_count': 2}
line = result_to_json(result)

results = normalize_urls(urls, keep_tracking=True, strip=['session'], keep=['ref'])
```

`normalize_url(url, *, keep_userinfo=False, keep_tracking=False, strip=(), keep=(), input_index=0)`；`normalize_urls(urls, ...)` 按顺序编号，任一输入无效都会抛出 `InvalidURLError`（`ValueError` 的子类），且不返回部分结果。`canonicalize_url` 是 `normalize_url` 的别名。

## 测试

```sh
python -m unittest discover -s tests -v
```

测试不联网、不安装任何内容。CLI 测试会在临时目录创建输入文件，并验证其只读处理（内容、大小、mtime 均保持不变）。

## 许可

MIT；见 [LICENSE](LICENSE)。