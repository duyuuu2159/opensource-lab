# json-diff-cli · 看清 JSON 改了什么

[English](README.md) | [简体中文](README.zh-CN.md)

对比两份 API 响应、配置文件或测试快照，过滤每次都会变的字段。只读取本地 UTF-8 文件（可带 BOM），不联网、不改写原件。需要 Python 3.10+，无第三方依赖。

## 先试一次

在本目录运行。以下命令使用仓库中的两份示例，不需要安装：

```powershell
python -m json_diff_cli examples/before.json examples/after.json --ignore-path /meta/generatedAt --format text
```

时间戳和数值都变了。跳过时间戳后，只剩一条：

```text
修改 "/meta/value"：1 → 2
```

这条命令正常退出时返回 **1**，表示发现差异，并非执行失败。继续加上 `--ignore-path /meta/value`，就会看到「未发现差异」，退出码变成 `0`。

## 选对要忽略的路径

`--ignore-path` 可重复，按 JSON Pointer 定位一个值及其整棵子树。**不匹配前缀，不支持通配符，也不改变数组下标。**

| 想跳过的内容 | 参数 |
| --- | --- |
| `meta` 下的全部字段，不影响 `metadata` | `--ignore-path /meta` |
| 数组中第一个对象的 `id` | `--ignore-path /items/0/id` |
| 键名为 `a/b~c` 的字段 | `--ignore-path /a~1b~0c` |
| 键名为空字符串的字段 | `--ignore-path /` |
| 根值（仍校验两份输入） | `--ignore-path=` |

键里的 `/` 写作 `~1`，`~` 写作 `~0`。新增、删除或整体替换的对象只报告父路径一次：若整个 `meta` 都是新增的，应忽略 `/meta`，而非 `/meta/generatedAt`。**忽略路径不是脱敏**，父节点的值仍可能包含子字段。

## 给脚本用

省略 `--format text`，标准输出只有 JSON 数组。指针 `""` 表示根值。`change` 的 `added`、`removed`、`changed` 分别表示新增、删除、修改。缺失的一侧也填 `null`，所以要用 `change` 区分缺失和实际的 JSON `null`。

```powershell
python -m json_diff_cli examples/before.json examples/after.json --ignore-path /meta/generatedAt
```

```json
[
  {
    "change": "changed",
    "left": 1,
    "path": "/meta/value",
    "right": 2
  }
]
```

| 退出码 | 含义 |
| --- | --- |
| `0` | 过滤后无差异，默认输出 `[]` |
| `1` | 有差异，可读取标准输出 |
| `2` | 文件无法读取、JSON 有误或参数不合法；请查看标准错误 |

数组按位置比较，对象按键名排序。布尔值与数字不同，`1` 和 `1.0` 视为相等。小数使用 Python 浮点数，比较的不是数字原文。

## Python 调用与测试

```python
from json_diff_cli import diff_json

changes = diff_json({"id": 1, "n": 2}, {"id": 2, "n": 3}, ignore_paths=["/id"])
assert [item["path"] for item in changes] == ["/n"]
```

```powershell
python -B -m unittest discover -s tests -v
```

采用 [MIT 许可](LICENSE)。
