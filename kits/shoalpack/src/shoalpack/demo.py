"""Two small examples, usable offline without Git. See tests/test_demo.py for provenance."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from .bundle import build

LICENSE = """MIT License

Copyright (c) 2026 ShoalPack contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""

EXAMPLES = {
    "minute-dial": {
        "README.md": "# Minute Dial\n\nFormat elapsed time. Try `python dial.py 3672` → 1:01:12.\n",
        "README.zh-CN.md": "# 时间表盘\n\n输入总秒数，显示时、分、秒。例：`python dial.py 3672` → 1:01:12。\n",
        "dial.py": (
            '"""Format a whole number of elapsed seconds."""\n'
            'import argparse\n\n'
            'args = argparse.ArgumentParser(description=__doc__)\n'
            'args.add_argument("seconds", type=int)\n'
            'seconds = args.parse_args().seconds\n'
            'if seconds < 0:\n'
            '    args.error("Expected a non-negative number")\n'
            'hours, rest = divmod(seconds, 3600)\n'
            'minutes, rest = divmod(rest, 60)\n'
            'print(f"{hours}:{minutes:02}:{rest:02}")\n'
        ),
        "LICENSE": LICENSE,
    },
    "pocket-bars": {
        "README.md": "# Pocket Bars\n\nPlot whole numbers. Try `python bars.py 2 4 8`.\n",
        "README.zh-CN.md": "# 口袋条形图\n\n用井号绘制非负整数。例：`python bars.py 2 4 8`。\n",
        "bars.py": (
            '"""Print a chart using at most 20 columns."""\n'
            'import argparse\n\n'
            'args = argparse.ArgumentParser(description=__doc__)\n'
            'args.add_argument("values", nargs="+", type=int)\n'
            'values = args.parse_args().values\n'
            'if min(values) < 0:\n'
            '    args.error("Expected non-negative numbers")\n'
            'peak = max(1, max(values))\n'
            'for value in values:\n'
            '    width = (value * 20 + peak // 2) // peak\n'
            '    print("#" * width, value)\n'
        ),
        "LICENSE": LICENSE,
    },
}

COMMITS = {
    "minute-dial": "d5279cfa1aa3f4edfb8b89b4734156ca546aa0c3",
    "pocket-bars": "6669c93eb73365806159078f88c7d8e95e1f40a2",
}


def demo(output):
    """Exercise the ordinary pack path using two small verified fixture snapshots."""
    output = Path(output)
    with TemporaryDirectory(dir=output.absolute().parent, prefix=".shoal-demo-") as tmp:
        paths = []
        for name, files in EXAMPLES.items():
            path = Path(tmp) / (name + ".zip")
            with ZipFile(path, "w") as z:
                z.comment = COMMITS[name].encode("ascii")
                for key, text in files.items():
                    z.writestr(name + "/" + key, text.encode())
            paths.append(path)
        return build(paths, output, "Pocket tools · 口袋工具")
