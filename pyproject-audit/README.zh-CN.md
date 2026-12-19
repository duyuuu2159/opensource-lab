# pyproject-audit

[English](README.md) | [简体中文](README.zh-CN.md)

`pyproject-audit` 对 Python 项目元数据和导入项进行静态检查。它使用 Python 3.11+ 标准库中的 `tomllib` 读取 `pyproject.toml`，不会导入或执行被审计包，并输出确定性的 JSON；JSON 只包含问题 code 和字段标识符，不包含元数据值。

## 运行

```sh
python -B -m pyproject_audit ./some-project
python -B -m pyproject_audit ./workspace --recursive
```

检查必需的 `[project]` 字段（`name`、`version`、`description`、`requires-python`）、根目录的 `README.md` 和任何声明的 README 文件、控制台脚本目标模块、动态元数据，以及未在 `dependencies` 或 `optional-dependencies` 中声明的导入项。源代码导入通过 `ast` 解析；工具不会跟踪动态导入，且可能会把测试目录之外使用的可选导入标记出来。它不会安装依赖、导入项目代码或打印字段值。递归搜索会跳过 `.git`、`.venv`、`build`、`dist`、测试目录和符号链接目录。

退出状态：没有发现时为 `0`，发现审计问题时为 `1`，输入不可读、TOML 格式错误或根目录无效时为 `2`。动态字段会作为审计发现列出，因为无法通过静态方式检查其值。

## 测试

```sh
python -B -m unittest discover -s tests -v
```

Python 3.11+；运行时仅使用标准库。采用 MIT 许可证；详见 `LICENSE`。
