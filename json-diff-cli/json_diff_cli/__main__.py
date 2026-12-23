"""Command-line entry point."""

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

from .core import diff_json, validate_pointer


def _pointer_arg(value: str) -> str:
    try:
        return validate_pointer(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc


def _reject_constant(value: str) -> None:
    raise ValueError(f"不支持非标准 JSON 数值：{value}")


def _finite_float(value: str) -> float:
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("JSON 数字超出浮点数范围")
    return number


def _read(path: Path) -> Any:
    try:
        return json.loads(
            path.read_text(encoding="utf-8-sig"),
            parse_constant=_reject_constant,
            parse_float=_finite_float,
        )
    except json.JSONDecodeError as exc:
        raise ValueError(f"{path}：JSON 格式错误，第 {exc.lineno} 行，第 {exc.colno} 列：{exc.msg}") from exc
    except UnicodeDecodeError as exc:
        raise ValueError(f"{path}：请使用 UTF-8 编码保存文件") from exc
    except OSError as exc:
        raise ValueError(f"无法读取 {path}：{exc.strerror}") from exc
    except ValueError as exc:
        raise ValueError(f"{path}：{exc}") from exc


def _text(changes: list[dict[str, Any]]) -> str:
    def show(value: Any) -> str:
        return json.dumps(value, ensure_ascii=False, sort_keys=True)

    lines = []
    for item in changes:
        path = show(item["path"]) if item["path"] else "根值"
        if item["change"] == "added":
            lines.append(f'新增 {path}：{show(item["right"])}')
        elif item["change"] == "removed":
            lines.append(f'删除 {path}：{show(item["left"])}')
        else:
            lines.append(f'修改 {path}：{show(item["left"])} → {show(item["right"])}')
    return "\n".join(lines) if lines else "未发现差异"


def _print(value: str, stream: Any) -> None:
    # Old Windows pipes may use GBK. Escape only unencodable characters.
    encoding = getattr(stream, "encoding", None) or "utf-8"
    print(value.encode(encoding, "backslashreplace").decode(encoding), file=stream)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="比较两份 JSON 文件的结构和内容，不改写输入文件。",
        epilog="退出码：0 无差异，1 有差异，2 输入错误。",
        add_help=False,
        allow_abbrev=False,
    )
    inputs = parser.add_argument_group("输入文件")
    inputs.add_argument("left", type=Path, help="原始 JSON 文件（UTF-8）")
    inputs.add_argument("right", type=Path, help="对比 JSON 文件（UTF-8）")
    options = parser.add_argument_group("选项")
    options.add_argument("-h", "--help", action="help", help="显示帮助并退出")
    options.add_argument(
        "--ignore-path", action="append", default=[], metavar="POINTER", type=_pointer_arg,
        help="按 JSON Pointer 跳过字段及其子树，可重复指定，例如 /meta/generatedAt",
    )
    options.add_argument(
        "--format", choices=("json", "text"), default="json",
        help="json 输出结构化差异（默认）；text 输出中文逐行对比",
    )
    args = parser.parse_args(argv)
    try:
        changes = diff_json(_read(args.left), _read(args.right), ignore_paths=args.ignore_path)
        if args.format == "text":
            _print(_text(changes), sys.stdout)
        else:
            print(json.dumps(changes, indent=2, sort_keys=True, allow_nan=False))
    except RecursionError:
        _print("json-diff: JSON 嵌套过深，无法比较", sys.stderr)
        return 2
    except ValueError as exc:
        _print(f"json-diff: {exc}", sys.stderr)
        return 2
    return 1 if changes else 0


if __name__ == "__main__":
    raise SystemExit(main())
