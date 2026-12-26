"""Build a portable standard-library application from this checkout.

Usage: python tools/portable.py [new-output.pyz]
"""

import argparse
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
MAIN = b"from kerfwise.__main__ import main\nraise SystemExit(main())\n"


def build(output: Path) -> None:
    entries = {"__main__.py": MAIN, "LICENSE": (ROOT / "LICENSE").read_bytes()}
    for path in sorted((ROOT / "src" / "kerfwise").glob("*.py")):
        entries["kerfwise/" + path.name] = path.read_bytes()
    output.parent.mkdir(exist_ok=True, parents=True)
    with ZipFile(output, "x") as archive:
        for name, data in entries.items():
            info = ZipInfo(name)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data, compress_type=ZIP_DEFLATED)
    print(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", nargs="?", type=Path, default=ROOT / "dist" / "kerfwise.pyz")
    build(parser.parse_args().output)
