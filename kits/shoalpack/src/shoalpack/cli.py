"""Command-line interface: all progress data goes to stdout as UTF-8 JSON."""

import argparse
import json
from pathlib import Path
import sys

from .demo import demo
from .bundle import BundleError, build, compare, snapshot, verify


def parser():
    p = argparse.ArgumentParser(prog="shoalpack", description="Portable multi-project source handoffs")
    commands = p.add_subparsers(dest="cmd", required=True)
    sample = commands.add_parser("demo", help="Pack two included, runnable Python projects (no Git needed)")
    sample.add_argument("-o", "--output", required=True, type=Path)
    take = commands.add_parser("take", help="Archive a trusted local repository's committed HEAD")
    take.add_argument("directory", type=Path)
    take.add_argument("--name", help="Single portable folder name (defaults to the directory name)")
    take.add_argument("-o", "--output", required=True, type=Path)
    pack = commands.add_parser("pack", help="Merge prefixed Git ZIPs, preserving source bytes")
    pack.add_argument("inputs", type=Path, nargs="+")
    pack.add_argument("-o", "--output", required=True, type=Path)
    pack.add_argument("--title", default="Source collection")
    check = commands.add_parser("verify", help="Validate paths, checksums, index and project metadata")
    check.add_argument("archive", type=Path)
    check.add_argument("--expect", help="External SHA-256 of the entire collection")
    diff = commands.add_parser("diff", help="Compare two verified collections")
    diff.add_argument("before", type=Path)
    diff.add_argument("after", type=Path)
    for command in (sample, take, pack, check, diff):
        command.add_argument("--lang", choices=("en", "zh", "zh-CN"), default="en",
                             help="中文摘要写到标准错误流；标准输出始终为 JSON")
    return p


def summary(cmd, result):
    if cmd == "diff":
        if not any(result.values()):
            return "两个合集的项目版本和文件内容一致。"
        return (f"项目：新增 {len(result['added'])}，移除 {len(result['removed'])}，版本变化 {len(result['revised'])}；"
                f"文件：新增 {len(result['files_added'])}，移除 {len(result['files_removed'])}，修改 {len(result['files_changed'])}。")
    if cmd == "take":
        return f"已生成源码快照：{result['files']} 个文件，{result['bytes']:,} 字节。"
    projects = result["projects"]
    translated = sum(p["chinese"] for p in projects)
    return (f"核验通过：{len(projects)} 个项目，{result['source_files']} 个源码文件，"
            f"{result['source_bytes']:,} 字节，含中文说明 {translated}/{len(projects)}。")


def diagnostic(exc):
    reasons = {
        "Collection checksum mismatch": "合集校验值不一致。请暂停使用，向发布者核对完整 ZIP 的 SHA-256 和 --expect 参数。",
        "Output already exists": "输出文件已存在，请用 -o 指定新文件名。",
        "Output must end in .zip": "输出文件名应以 .zip 结尾。",
        "Expected a bounded collection": "请检查合集路径、文件是否存在以及大小限制。",
        "Invalid collection layout": "合集结构不完整，请确认选择的是 pack 生成的合集。",
        "Unreadable ZIP or CRC mismatch": "ZIP 无法读取或内容损坏，请重新获取文件。",
        "Duplicate project name": "项目名重复，请为每个项目指定不同的目录名称。",
        "Select the repository root": "请选择 Git 仓库的根目录。",
    }
    return reasons.get(str(exc), "操作失败，请核对输入与输出路径。详情：" + str(exc))


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        if args.cmd == "demo":
            result = demo(args.output)
        elif args.cmd == "take":
            result = snapshot(args.directory, args.output, args.name or args.directory.resolve().name)
        elif args.cmd == "pack":
            result = build(args.inputs, args.output, args.title)
        elif args.cmd == "diff":
            result = compare(args.before, args.after)
        else:
            result = verify(args.archive, args.expect)
    except (OSError, BundleError, UnicodeError) as exc:
        print(f"shoalpack: {diagnostic(exc) if args.lang != 'en' else exc}", file=sys.stderr)
        return 2
    data = (json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode()
    sys.stdout.buffer.write(data)
    if args.lang != "en":
        print("shoalpack: " + summary(args.cmd, result), file=sys.stderr)
    return 1 if args.cmd == "diff" and any(result.values()) else 0
