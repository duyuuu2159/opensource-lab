"""Exercise the additional packages from source, each in its own process."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
KITS = ROOT / 'kits'


def main():
    names = sorted(p.parent.name for p in KITS.glob('*/pyproject.toml'))
    if not names or names != sorted(json.loads((KITS/'sources.json').read_bytes())):
        raise ValueError('Update kits/sources.json to match the Python packages')
    failed = []
    for name in names:
        d = KITS / name
        if not (d/'LICENSE').is_file() or not list((d/'tests').glob('test*.py')):
            raise ValueError('Missing license or tests: '+name)
        with tempfile.TemporaryDirectory() as temp:
            print('===',name,'===',flush=True)
            src = d/'src' if (d/'src').is_dir() else d
            env = dict(os.environ, PYTHONPATH=str(src), PYTHONUTF8='1', PYTHONDONTWRITEBYTECODE='1', TMP=temp, TEMP=temp, TMPDIR=temp)
            result = subprocess.run([sys.executable,'-B','-m','unittest','discover','-s','tests','-v'],cwd=d,env=env)
            if result.returncode:
                failed.append(name)
    print('Kit suites:',len(names),'failed:',len(failed),*failed)
    return int(bool(failed))


if __name__ == '__main__':
    raise SystemExit(main())
