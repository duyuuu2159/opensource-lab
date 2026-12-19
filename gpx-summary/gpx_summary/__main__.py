"""Command-line interface for gpx-summary."""
import argparse
import json
from pathlib import Path
import sys
from .core import GPXError, summarize_gpx

def main(argv=None):
    parser = argparse.ArgumentParser(prog='gpx-summary', description='Summarize GPX 1.1 tracks offline.')
    parser.add_argument('path', nargs='?', default='-', help='GPX file or - for stdin')
    args = parser.parse_args(argv)
    try:
        if args.path == '-':
            stream = sys.stdin
            buffer = getattr(stream, 'buffer', None)
            data = buffer.read() if buffer is not None else stream.read()
        else:
            data = Path(args.path).read_bytes()
        report = summarize_gpx(data)
        payload = json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + '\n'
    except (OSError, UnicodeError, GPXError, ValueError) as exc:
        print(f'gpx-summary: {exc}', file=sys.stderr)
        return 2
    stdout = sys.stdout
    binary = getattr(stdout, 'buffer', None)
    if binary is not None:
        binary.write(payload.encode('utf-8'))
        binary.flush()
    else:
        stdout.write(payload)
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
