"""Command-line interface for Fieldloom recipes and renderers."""
from __future__ import annotations
import argparse
import json
import math
import os
from pathlib import Path
import sys
import tempfile
from typing import Sequence
from . import __version__
from .canvas import encode_png, render_raster, render_svg_poster
from .color import available_palettes
from .fields import SCALAR_FIELDS, VECTOR_FIELDS
from .recipe import RecipeError, TEMPLATES, load_recipe, normalize_recipe, slugify_name

def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="fieldloom", description="Render deterministic procedural art offline.")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list", help="list field types, palettes, templates, and modes")
    validate = commands.add_parser("validate", help="validate a JSON recipe without writing files")
    validate.add_argument("recipe")
    init = commands.add_parser("init", help="write a starter recipe")
    init.add_argument("output")
    init.add_argument("--template", choices=sorted(TEMPLATES), default="ripple")
    init.add_argument("--force", action="store_true")
    render = commands.add_parser("render", help="render a PNG raster and/or SVG poster")
    render.add_argument("recipe")
    render.add_argument("--output", default="output")
    render.add_argument("--format", choices=("auto", "png", "svg", "both"), default="auto")
    render.add_argument("--scale", type=float, default=1.0)
    render.add_argument("--width", type=int)
    render.add_argument("--height", type=int)
    render.add_argument("--palette")
    render.add_argument("--png-level", type=int)
    render.add_argument("--seed", type=int)
    return parser

def _json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n"

def _atomic_write(path: Path, payload: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="wb", dir=path.parent, prefix=f".{path.name}.", suffix=".tmp", delete=False) as handle:
            temporary = handle.name
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
        temporary = None
    finally:
        if temporary is not None:
            try:
                os.unlink(temporary)
            except OSError:
                pass

def _summary(recipe):
    return {"valid": True, "name": recipe["name"], "mode": recipe["mode"], "width": recipe["width"], "height": recipe["height"]}

def _render(recipe, args):
    if not math.isfinite(args.scale) or args.scale <= 0:
        raise RecipeError("scale must be finite and greater than zero")
    width = args.width if args.width is not None else math.floor(recipe["width"] * args.scale + 0.5)
    height = args.height if args.height is not None else math.floor(recipe["height"] * args.scale + 0.5)
    if isinstance(width, bool) or not isinstance(width, int) or not 1 <= width <= 8192:
        raise RecipeError("rendered width must be an integer between 1 and 8192")
    if isinstance(height, bool) or not isinstance(height, int) or not 1 <= height <= 8192:
        raise RecipeError("rendered height must be an integer between 1 and 8192")
    effective = dict(recipe)
    if args.palette is not None:
        effective["color"] = dict(recipe["color"], palette=args.palette)
    if args.png_level is not None:
        effective["png"] = dict(recipe["png"], compress_level=args.png_level)
    if args.seed is not None:
        effective["poster"] = dict(recipe["poster"], seed=args.seed)
    effective = normalize_recipe(effective)
    output_format = args.format
    if output_format == "auto":
        output_format = {"raster": "png", "poster": "svg", "both": "both"}[effective["mode"]]
    payloads: list[tuple[str, bytes]] = []
    if output_format in {"png", "both"}:
        color = effective["color"]
        raster = render_raster(
            effective["field"], width=width, height=height, palette=color["palette"],
            space=color["space"], cyclic=color["cyclic"], invert=color["invert"],
            clip=tuple(color["clip"]), gamma=color["gamma"],
        )
        payloads.append(("png", encode_png(raster, compress_level=effective["png"]["compress_level"])))
    if output_format in {"svg", "both"}:
        color, poster = effective["color"], effective["poster"]
        svg = render_svg_poster(
            effective["field"], effective["flow"], width=width, height=height,
            palette=color["palette"], background=poster["background"],
            streamlines=poster["streamlines"], steps=poster["steps"], step=poster["step"],
            opacity=poster["opacity"], stroke_width=poster["stroke_width"], seed=poster["seed"],
        )
        payloads.append(("svg", svg.encode("utf-8")))
    output_dir = Path(args.output)
    if output_dir.exists() and not output_dir.is_dir():
        raise RecipeError("output path exists and is not a directory")
    file_stem = slugify_name(effective["name"])
    filenames = [(kind, output_dir / f"{file_stem}.{kind}") for kind, _ in payloads]
    # Render and serialize every artifact before touching output paths.
    manifest_files = []
    output_dir.mkdir(parents=True, exist_ok=True)
    for (kind, data), (_same_kind, path) in zip(payloads, filenames):
        _atomic_write(path, data)
        manifest_files.append(str(path))
    return {"name": effective["name"], "mode": effective["mode"], "width": width, "height": height, "files": manifest_files}

def main(argv: Sequence[str] | None = None) -> int:
    parser = _parser()
    try:
        args = parser.parse_args(argv)
        if args.command == "list":
            payload = {"fields": list(SCALAR_FIELDS), "vector_fields": list(VECTOR_FIELDS), "palettes": available_palettes(), "templates": sorted(TEMPLATES), "modes": ["raster", "poster", "both"]}
            sys.stdout.write(_json(payload))
            return 0
        if args.command == "validate":
            recipe = load_recipe(args.recipe)
            sys.stdout.write(_json(_summary(recipe)))
            return 0
        if args.command == "init":
            path = Path(args.output)
            if path.exists() and not args.force:
                raise RecipeError("output already exists; pass --force to replace it")
            template = json.loads(json.dumps(TEMPLATES[args.template]))
            template["name"] = slugify_name(path.stem)
            recipe = normalize_recipe(template)
            _atomic_write(path, (_json(recipe)).encode("utf-8"))
            sys.stdout.write(_json({"written": str(path)}))
            return 0
        recipe = load_recipe(args.recipe)
        sys.stdout.write(_json(_render(recipe, args)))
        return 0
    except (RecipeError, ValueError, TypeError, OSError, OverflowError) as exc:
        print(f"fieldloom: error: {exc}", file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
