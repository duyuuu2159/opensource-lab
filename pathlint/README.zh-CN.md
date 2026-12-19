# pathlint

[English](README.md) | [简体中文](README.zh-CN.md)

`pathlint` 是一个零依赖、只用 Python 标准库的相对路径可移植性检查器。它递归检查目录内的文件名与目录名，只读取目录项和文件元数据，不改名、不删除、不创建、不改写任何被扫描内容，也不提交 Git。

## 需求与环境

- Python 3.9 及以上。
- 运行时零依赖；测试仅用 `unittest`。
- 支持 Windows、Linux 与 macOS。

## 使用

在项目根目录（即含有 `pyproject.toml` 和 `pathlint/` 包的目录）运行：

```sh
python -m pathlint .
python -m pathlint path/to/tree
python -m pathlint path/to/tree --max-depth 2
python -m pathlint --max-depth 0 path/to/tree
```

也可以把项目装入自己的虚拟环境后使用 `pathlint` 控制台脚本或 `python -m pathlint`：

```sh
python -m pip install .
```

参数：

- `directory`：要扫描的目录，默认为当前目录 `.`。
- `--max-depth N`：可选，非负十进制整数，默认不限深度。根目录深度为 0，根目录的直接子项深度为 1。只检查深度不超过 N 的项，深度达到 N 的目录不再打开。`N=0` 不扫描任何项，`scanned_dirs` 与 `scanned_entries` 均为 0。

## 退出码

| 退出码 | 含义 |
| --- | --- |
| `0` | 扫描完成且没有任何发现。 |
| `1` | 扫描完成且至少有一条发现。 |
| `2` | 参数错误、扫描根不可访问、扫描根不是目录或目录/条目元数据读取失败；错误写入 stderr，stdout 不输出 JSON。 |

## JSON 输出

stdout 输出一个带缩进的 JSON 对象，字段顺序固定，末尾有换行；非 ASCII 名称用 `\uXXXX` 转义，在任何终端编码下都保持字节稳定。发现按 `(path, code, component, detail)` 排序，同一目录扫描的输出不依赖文件系统返回顺序。

```json
{
  "scanned_dirs": 2,
  "scanned_entries": 3,
  "findings": [
    {
      "code": "reserved_device_name",
      "path": "nested/CON.txt",
      "component": "CON.txt",
      "detail": "matches Windows reserved device name 'CON'; extensions do not make it portable"
    },
    {
      "code": "trailing_space_or_dot",
      "path": "nested/trailing.",
      "component": "trailing.",
      "detail": "has a trailing period; Windows strips trailing spaces and periods"
    }
  ],
  "summary": {
    "total": 2,
    "by_code": {
      "reserved_device_name": 1,
      "invalid_character": 0,
      "trailing_space_or_dot": 1,
      "empty_component": 0,
      "component_too_long": 0,
      "case_collision": 0
    }
  }
}
```

- `scanned_dirs`：实际打开并枚举的目录数，包含扫描根（只要打开过）。因 `--max-depth` 未打开的目录不计入。
- `scanned_entries`：在这些目录中实际枚举到的所有直接目录项数量，文件和目录都计，符号链接计为一项。只枚举而不深入。
- `findings`：每条包含 `code`、`path`、`component`、`detail`。
  - `path`：相对扫描根的路径，统一用 `/` 分隔；指向有问题的那个组件，包括该组件本身，不包含其子项。
  - `component`：出问题的单个路径组件（原始拼写）。空组件对应的值固定为空字符串 `""`。
  - `detail`：面向人的英文说明，包含命中的设备名、字符码点、长度或与之冲突的名称。
- `summary.total`：发现条数，等于 `findings` 长度。
- `summary.by_code`：固定包含六个 code 的计数，没有命中的记为 0；各计数之和等于 `total`。

## 规则与 code

`lint_relative_path(relative_path)` 是纯函数：不读写文件系统，不做 Unicode 规范化，只按 `/` 或 `\` 切分原始字符串并逐组件检查。返回值是 `Finding` 列表，`path` 始终为原始输入。扫描器和纯函数使用同一套组件规则。

| code | 命中条件 |
| --- | --- |
| `reserved_device_name` | 组件的第一个名称段（忽略尾部空格和点之后，第一个 `.` 之前）不分大小写等于 `CON`、`PRN`、`AUX`、`NUL`、`COM1` 到 `COM9`、`LPT1` 到 `LPT9`。`con.txt`、`NUL.tar.gz`、`aux   ` 等均命中。`COM0`、`COM10`、`console.txt` 等不命中。 |
| `invalid_character` | 组件含 `< > : " | ? *` 中任意字符，或含 Unicode 类别为 `Cc` 的控制字符（含 NUL、TAB、LF、CR、DEL、C1 控制字符）。每个组件合并为一条发现，`detail` 列出命中的字符或 `U+XXXX` 码点。 |
| `trailing_space_or_dot` | 组件以空格或 `.` 结尾。每个组件合并为一条发现。 |
| `empty_component` | 以 `/` 或 `\` 作为分隔符切开后出现空段：空字符串、开头分隔符、结尾分隔符、连续分隔符。每个多余的空段各一条，`detail` 给出从 1 开始的位置，`component` 为 `""`。 |
| `component_too_long` | 单组件超过 255 个 Unicode 字符，或 UTF-8 编码超过 255 字节。超过任一上限即命中；`detail` 给出实际字符数和字节数。例如 86 个汉字是 86 字符、258 字节，命中；64 个 emoji 是 64 字符、256 字节，命中。 |
| `case_collision` | 同一目录中两个或更多不同拼写的名字经 Unicode `casefold()` 后相同。冲突组内每个名字各一条发现，`detail` 列出同组其它拼写。三名字冲突产生三条发现，只比较同一父目录中的名字。 |

同一组件可同时产生多条不同 code 的发现；同类规则不会重复计数。`find_case_collisions(names, directory="")` 是用于比较同目录名称的纯函数。

### 扫描边界

- 不跟随任何符号链接（symlink）或 Windows 目录联接（junction）。它们本身作为一个目录项计入 `scanned_entries`，其名称照常检查；即使名字有发现，也不会打开链接目标。
- 扫描根本身如果是符号链接或 junction，直接报错并以退出码 2 结束。
- 文件通过 `lstat` 类接口识别类型，不解引用符号链接；不打开普通文件内容。读取目录或条目元数据失败时整体报错，退出码 2，不输出部分 JSON。
- 只读保证：库函数 `scan()` 只调用 `os.stat(..., follow_symlinks=False)`、`os.scandir()`、`os.path.isjunction()` 和目录项的只读方法。

## Python API

```python
from pathlint import lint_relative_path, scan

findings = lint_relative_path("docs/CON.txt/bad?.txt")
report = scan("some/directory", max_depth=2)
payload = report.to_dict()       # Same JSON structure as the CLI
print(report.summary())          # {"total": ..., "by_code": {...}}
```

- `lint_relative_path(relative_path: str) -> list[Finding]`。
- `find_case_collisions(names, directory="") -> list[Finding]`。
- `scan(root=".", max_depth=None) -> ScanReport`。`max_depth` 为 `None` 或非负整数；不合法抛 `ValueError`，根不可用或读取失败抛 `ScanError`。
- `Finding`、`ScanReport` 为不可变数据类，`to_dict()` 返回稳定字段顺序的字典。

## 测试

在项目根目录运行：

```sh
python -B -m unittest discover -s tests -v
```

测试全部基于标准库 `unittest`，使用系统临时目录并在清理阶段删除自建临时内容。设备名、非法字符、尾随空格/句点、空段和长度边界通过纯函数覆盖，不依赖文件系统能创建这些名字。真实目录测试覆盖多层干净目录、只读快照、`--max-depth`、大小写冲突、symlink 跳过与拒绝 symlink 根。对于大小写不敏感的文件系统，创建第二个不同大小写拼写会触发 `SkipTest`；对于没有 symlink 权限或功能的系统，symlink 相关测试标记 skip。读取目录失败的测试用 mock 注入 `PermissionError`，不依赖管理员权限。

## 已知边界

- 不检查绝对路径、盘符、UNC 前缀或 `..` 路径穿越；输入按相对路径处理。
- 只检查名称可移植性；Win32 长路径前缀、路径总长度限制和文件系统配额不在检查范围内。
- `lint_relative_path` 不提供也不执行重命名修复。

## 许可

MIT；见 `LICENSE`。
