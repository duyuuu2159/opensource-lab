"""Command line interface for TileLoom."""

import argparse
import sys
from pathlib import Path

from PIL import Image

from . import __version__, convert, write_bundle


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="tileloom",
        description="把 PNG/JPEG 图片整理成可打印的十字绣、拼豆或像素手工图纸。",
        epilog="在浏览器中打开 print.html；纵向按 100% 打印，并核对 20 毫米校准尺。",
        allow_abbrev=False,
    )
    p.add_argument("--version", action="version", version=f"TileLoom {__version__}")
    p.add_argument("image", type=Path, help="输入 PNG 或 JPEG 图片")
    p.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path("tileloom-out"),
        help="新建输出目录（默认：tileloom-out）",
    )
    p.add_argument(
        "--title", default="Untitled", help="每张图纸上的标题（最多 32 个字符）"
    )
    p.add_argument(
        "--width",
        type=int,
        help="目标格宽；同时指定高度时按比例放入外框",
    )
    p.add_argument(
        "--height", type=int, help="目标格高（默认最长边最多 60 格，不放大小图）"
    )
    inks = p.add_mutually_exclusive_group()
    inks.add_argument("-c", "--colors", type=int, help="自动配色上限：1–24（默认：12）")
    inks.add_argument("--palette", nargs="+", help="按符号顺序指定六位 RGB 色值")
    transparency = p.add_mutually_exclusive_group()
    transparency.add_argument(
        "--alpha", type=int, help="低于阈值的透明格留空（1–255；默认：128）"
    )
    transparency.add_argument(
        "--matte", help="将采样格合成到此六位 RGB 底色，而不是跳过透明格"
    )
    p.add_argument(
        "--pixelated", action="store_true", help="使用最近邻采样，适合像素画"
    )
    p.add_argument(
        "--dither", action="store_true", help="使用蛇形 Floyd–Steinberg 误差扩散"
    )
    p.add_argument("--paper", choices=("a4", "letter"), default="a4", help="纸型（默认：a4）")
    p.add_argument(
        "--language",
        choices=("zh-CN", "en"),
        default="zh-CN",
        help="命令行摘要、打印书、图纸和用量表的语言（默认：zh-CN）",
    )
    p.add_argument(
        "--tile",
        nargs=2,
        type=int,
        metavar=("COLUMNS", "ROWS"),
        help="每张图纸的格数（A4 默认 30×40；Letter 默认 30×36）",
    )
    p.add_argument(
        "--mono",
        action="store_true",
        help="省墨模式：符号页不填色，总览保留彩色",
    )
    return p


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        pattern = convert(
            args.image,
            width=args.width,
            height=args.height,
            colors=args.colors,
            palette=args.palette,
            alpha=args.alpha,
            matte=args.matte,
            pixelated=args.pixelated,
            dither=args.dither,
        )
        layout = write_bundle(
            pattern,
            args.output,
            title=args.title,
            paper=args.paper,
            tile=tuple(args.tile) if args.tile else None,
            mono=args.mono,
            locale=args.language,
        )
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as error:
        print(f"tileloom: {error}", file=sys.stderr)
        return 2
    if args.language == "zh-CN":
        summary = (
            f"{pattern.width} × {pattern.height} 格 | 已填 {pattern.total} 格 | "
            f"{len(pattern.palette)} 色 | {len(layout.pages)} 张图纸 + 总览"
        )
    else:
        summary = (
            f"{pattern.width} x {pattern.height} | {pattern.total} filled | "
            f"{len(pattern.palette)} colors | {len(layout.pages)} sheets + overview"
        )
    message = f"{summary}\n{args.output / 'print.html'}\n"
    try:
        sys.stdout.write(message)
    except UnicodeEncodeError:
        # A legacy Windows pipe may not support Chinese. Keep both lines together
        # in UTF-8 rather than reporting failure after the export has succeeded.
        sys.stdout.buffer.write(message.encode("utf-8"))
    return 0
