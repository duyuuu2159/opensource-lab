# urlcanon

离线 URL 规范化与隐私清洗。纯 Python 标准库实现，运行时零依赖；不发任何网络请求，不解析 DNS，不读写输入以外的文件。

## 安装与运行

Python >= 3.9。源码树内直接运行，无需安装：

```sh
python -m urlcanon 'HTTPS://Example.COM:443/a?b=2&a=1#top'
```

或本地安装后使用同名命令 `urlcanon`（构建后端 setuptools，仅构建期需要）：

```sh
python -m pip install .
urlcanon --version
```

## 规范化规则

| 项 | 规则 |
| --- | --- |
| scheme | 小写。任何 `[A-Za-z][A-Za-z0-9+.-]*` scheme 都接受。 |
| host | 按文本小写；IPv6 必须带方括号，解析校验后原样保留内部写法并整体小写；不做 IDNA、不删末尾点、不做 DNS。 |
| 默认端口 | 仅 `http:80`、`https:443` 省略；`0080`、`0443` 这类等价数字写法同样命中。其他端口保留并规范为十进制（`08443` → `8443`）。scheme 大小写不影响判断。 |
| 空端口 | `http://example.com:/` 的空端口数值视为未指定，写出时不带冒号。 |
| 路径 | 空路径写为 `/`；路径内的字母大小写、`%HH`、点段一律不动，不去尾斜杠。 |
| userinfo | 默认从输出中移除，`had_credentials` 为 `true`；`--keep-userinfo` 原样保留（含密码）。没有 `@` 时为 `false`。 |
| fragment | 一律移除（含空 fragment `#`），`had_fragment` 为 `true`。fragment 里若出现第二个 `#` 属于 fragment 内容。 |
| query | 按解码后的 key 稳定升序排序（Python Unicode 码点序）；同一 key 的多次出现保持原始先后。每个参数输出原始拼写，值不改写。 |
| 空 query 字段 | `?`、尾随 `&`、空段不计入 `query_count`，也不进 `removed_params`；全部字段被剥离且没有保留字段时，输出不带 `?`。 |

### 追踪参数

默认移除以下 key 并记入 `removed_params`：

- 前缀 `utm_`（小写，匹配 `utm_source`、`utm_medium`、`utm_campaign`、`utm_term`、`utm_content`、`utm_id` 及任何其他 `utm_*`）；
- 精确匹配 `fbclid`、`gclid`、`mc_eid`、`mc_cid`、`ref`。

`--keep-tracking` 关闭上述默认剥离。`--strip PARAM` 额外剥离指定 key，可重复。`--keep PARAM` 是例外名单，可重复，优先级最高：胜过 `--strip`、默认追踪名单和 `--keep-tracking` 的组合。

key 先做 decode 再比较：`%75tm_source` 与 `utm_source` 视为同一个 key，`ref=` 与 `ref` 一样命中，`?a=1%26ref%3D2` 中 `a` 的值不算独立 key。比较区分大小写，`Ref`、`UTM_Source` 不命中默认名单（需要时用 `--strip`）；`+` 解码为空格。**匹配规则同样作用于手写 `--strip`/`--keep` 的值**，所以带空格的 key 写 `--strip 'my param'`，不要写 `%20`。

## 输出

普通模式输出一个 JSON 数组，每个输入一个对象（即使只有一个输入），字段顺序固定如下，非法输入时不输出任何结果。紧凑、ASCII 转义（非 ASCII 字符写成 `\uXXXX`）、每对象一行：

```json
[
{"input_index":0,"normalized_url":"https://example.com/a?a=1&b=2","removed_params":["utm_source"],"had_credentials":false,"had_fragment":true,"changed":true,"query_count":2}
]
```

| 字段 | 类型 | 含义 |
| --- | --- | --- |
| `input_index` | int | 输入序号，从 0 起；`--batch` 为输入记录序号，`--file` 为行号减一。 |
| `normalized_url` | string | 规范化后的 URL，不含 fragment。 |
| `removed_params` | string[] | 被剥离参数的 key（解码后），按它们在原 query 中出现的顺序；同 key 出现几次记几次。只报告 key，不报告值；被移除的 userinfo 永不进入报告。 |
| `had_credentials` | bool | 输入的 authority 中是否含 `@`。即使 `--keep-userinfo` 也为 `true`。 |
| `had_fragment` | bool | 输入是否含 `#`（空 fragment 也算）。 |
| `changed` | bool | `normalized_url !=` 原始输入字符串（逐字符比较，含 fragment 与否）。 |
| `query_count` | int | 输出 URL 中保留的 query 参数个数（按出现次数计）。 |

单个结果对象可直接作为 `--batch` 的一行输入。

## 输入模式

三种互斥，恰好选一种；混用或都不给退出码 2。

```sh
# 1. 位置参数：可给多个 URL；以 '-' 开头的 URL 无法作为位置参数，改用 --file/stdin，或用 -- 分隔
python -m urlcanon 'https://EXAMPLE.com:443/?b=2&utm_source=x&a=1#f' 'http://Example.org'

# 2. 文件：UTF-8，每行一个 URL，行尾 LF 或 CRLF 去掉，其余字符原样；文件以只读方式打开，不改内容
python -m urlcanon --file urls.txt --strip session --keep ref

# 3. stdin：每行一个 URL（- 位置参数或 --file - 均可）
printf 'https://a.example/x?utm_campaign=c\nhttps://b.example/\n' | python -m urlcanon -
```

注意：普通模式加 `--file -` 时，stdin 仍是逐行纯文本 URL，不是 JSON。空行在逐行模式下是无效 URL（退出码 2）。文件末尾没有换行符的最后一行同样处理。

### `--batch`：逐行 JSON（JSON Lines，stdin `-` 或 `--file PATH`）

- 每行一个 UTF-8 JSON 对象，结构固定为 `{"url": "<绝对 URL>"}`；只接受这一个字段，多余字段、缺少字段、非对象、`url` 非字符串、非 JSON 文本均属无效输入。
- 每行之间以换行分隔，不允许跨行 JSON；空行无效。CRLF 行尾会先去掉再解析。
- 每行按输入顺序规范化，`input_index` 为该行在输入中的序号（从 0 起，等于行号减一）；空输入产生空输出、退出码 0。
- 普通模式的每个输出对象可直接作为输入行复用，只需保留 `url` 字段（下面用 Python 标准库取字段示例，不依赖 jq）：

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
| `--strip PARAM` | 额外剥离，可重复。 |
| `--keep PARAM` | 例外保留，可重复，优先级最高。 |
| `--file PATH` | 逐行读文件；`-` 表示 stdin。 |
| `--batch` | 行输入为 JSON 记录而非纯 URL；需配合 `-` 或 `--file`。 |
| `-` | 位置参数里单独出现表示从 stdin 逐行读 URL。 |
| `--version` / `-h` | 版本 / 帮助，退出码 0。 |
| `--` | 选项结束符，之后的位置参数一律当 URL。 |

## 无效输入与退出码

| 退出码 | 含义 |
| --- | --- |
| 0 | 全部成功，结果已写到 stdout。 |
| 2 | 无效 URL、无效 JSON 记录、空/非法选项值、输入模式用法错误。 |
| 1 | 操作系统 I/O 失败（文件打不开、读写失败等）。 |

整批原子：任一输入无效则退出 2，stdout 一个字节都不写，错误只报行号/序号与原因，不回显 URL（避免把凭据打到日志）。前面的有效输入不会产生半截 JSON。

以下情况判为无效：空串、没有 scheme、scheme 非 `[A-Za-z][A-Za-z0-9+.-]*`、缺 `//`（如 `mailto:`、`http:example.com`）、空 host、userinfo 里出现第二个未编码的 `@`（只按最后一个 `@` 切分，之前的算 userinfo）、host 含非法字符或 `%`、端口非数字或超过 65535、IPv6 缺右括号/含非法地址/带非法 zone、path/query/fragment/userinfo 里 `%` 后不是两个十六进制位、URL 中出现空白、ASCII 控制字符、DEL、非 ASCII 空白（含全角空格）、`< > " { } | \ ^` 反引号 中任一个。非 ASCII 字母等 Unicode 字符本身允许出现在 path/query/fragment，输出时转义。

不检测：scheme 与主机语义是否匹配、域名是否存在、是否公网、路径穿越、host 长度上限。

## 作为库使用

```python
from urlcanon import InvalidURLError, normalize_url, normalize_urls, result_to_json

result = normalize_url('https://user:pw@EXAMPLE.com:443/p?b=2&utm_source=x&a=1#top', input_index=0)
# {'input_index': 0, 'normalized_url': 'https://example.com/p?a=1&b=2', 'removed_params': ['utm_source'],
#  'had_credentials': True, 'had_fragment': True, 'changed': True, 'query_count': 2}
line = result_to_json(result)

results = normalize_urls(urls, keep_tracking=True, strip=['session'], keep=['ref'])
```

`normalize_url(url, *, keep_userinfo=False, keep_tracking=False, strip=(), keep=(), input_index=0)`；`normalize_urls(urls, ...)` 按顺序编号，任一无效抛 `InvalidURLError`（`ValueError` 子类）且不返回半成品。`canonicalize_url` 是 `normalize_url` 的别名。

## 测试

```sh
python -m unittest discover -s tests -v
```

测试不联网、不安装任何东西，CLI 用例在临时目录里创建输入文件并校验其只读使用（内容、大小、mtime 不变）。

## 许可

MIT，见 [LICENSE](LICENSE)。
