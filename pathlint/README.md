# pathlint

[English](README.md) | [简体中文](README.zh-CN.md)

`pathlint` is a zero-dependency relative-path portability checker that uses only the Python standard library. It recursively checks file and directory names, reading directory entries and file metadata only. It does not rename, delete, create, or rewrite scanned content, and it does not commit to Git.

## Requirements and environment

- Python 3.9 or newer.
- Zero runtime dependencies; tests use only `unittest`.
- Supports Windows, Linux, and macOS.

## Usage

Run from the project root (the directory containing `pyproject.toml` and the `pathlint/` package):

```sh
python -m pathlint .
python -m pathlint path/to/tree
python -m pathlint path/to/tree --max-depth 2
python -m pathlint --max-depth 0 path/to/tree
```

You can also install the project into your own virtual environment, then use the `pathlint` console script or `python -m pathlint`:

```sh
python -m pip install .
```

Arguments:

- `directory`: directory to scan; defaults to the current directory, `.`.
- `--max-depth N`: optional non-negative decimal integer; depth is unlimited by default. The root has depth 0 and its direct children have depth 1. Only entries at a depth no greater than N are checked; directories at depth N are not opened. With `N=0`, no entries are scanned and both `scanned_dirs` and `scanned_entries` are 0.

## Exit codes

| Exit code | Meaning |
| --- | --- |
| `0` | Scan completed with no findings. |
| `1` | Scan completed with at least one finding. |
| `2` | Invalid arguments, inaccessible scan root, scan root is not a directory, or failure to read directory/entry metadata; the error is written to stderr and no JSON is written to stdout. |

## JSON output

stdout contains an indented JSON object with a fixed field order and a trailing newline. Non-ASCII names are escaped as `\uXXXX`, keeping output bytes stable across terminal encodings. Findings are sorted by `(path, code, component, detail)`, so the output for a directory scan does not depend on the order returned by the file system.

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

- `scanned_dirs`: number of directories actually opened and enumerated, including the scan root if it was opened. Directories not opened because of `--max-depth` are not counted.
- `scanned_entries`: number of direct entries actually enumerated in those directories; files and directories count, and a symlink counts as one entry. Entries are enumerated but not followed.
- `findings`: each item contains `code`, `path`, `component`, and `detail`.
  - `path`: path relative to the scan root, always using `/`; identifies the component with the issue, including that component but not its children.
  - `component`: the individual path component with the issue, in its original spelling. An empty component is represented by the fixed empty string `""`.
  - `detail`: human-readable English description containing the matched device name, character code point, length, or conflicting name.
- `summary.total`: number of findings, equal to the length of `findings`.
- `summary.by_code`: counts for six fixed codes; unmatched codes have a count of 0. The sum of the counts equals `total`.

## Rules and codes

`lint_relative_path(relative_path)` is a pure function: it does not access the file system or normalize Unicode. It splits the original string on `/` or `\` and checks each component. It returns a list of `Finding` objects, and `path` always retains the original input. The scanner and pure function use the same component rules.

| code | Condition |
| --- | --- |
| `reserved_device_name` | The first name segment of a component (after ignoring trailing spaces and periods, and taking the part before the first `.`) matches `CON`, `PRN`, `AUX`, `NUL`, `COM1` through `COM9`, or `LPT1` through `LPT9`, case-insensitively. `con.txt`, `NUL.tar.gz`, and `aux   ` are matches. `COM0`, `COM10`, and `console.txt` are not. |
| `invalid_character` | The component contains any of `< > : " | ? *` or a Unicode `Cc` control character (including NUL, TAB, LF, CR, DEL, and C1 controls). One finding is produced per component; `detail` lists the matched characters or their `U+XXXX` code points. |
| `trailing_space_or_dot` | The component ends in a space or `.`. One finding is produced per component. |
| `empty_component` | Splitting on `/` or `\` produces an empty segment: an empty string, a leading separator, a trailing separator, or consecutive separators. Each extra empty segment produces one finding. `detail` gives its 1-based position and `component` is `""`. |
| `component_too_long` | A component exceeds 255 Unicode characters or 255 UTF-8 bytes. Exceeding either limit triggers a finding; `detail` gives the actual character and byte counts. For example, 86 CJK characters are 86 characters and 258 bytes, so they trigger a finding; 64 emoji are 64 characters and 256 bytes, so they also trigger a finding. |
| `case_collision` | Two or more differently spelled names in the same directory have the same Unicode `casefold()` result. Each name in the collision group gets a finding, and `detail` lists the other spellings in that group. Three colliding names produce three findings. Only names with the same parent directory are compared. |

One component can produce findings with multiple different codes; a rule of the same kind is not counted more than once. `find_case_collisions(names, directory="")` is a pure function for comparing names in the same directory.

### Scan boundaries

- No symlink or Windows directory junction is followed. A link itself counts as one directory entry and its name is checked as usual; even if its name has a finding, its target is not opened.
- If the scan root itself is a symlink or junction, the program reports an error and exits with status 2.
- Entry types are identified using `lstat`-style interfaces without dereferencing symlinks; ordinary file contents are not opened. A failure to read a directory or entry's metadata aborts the scan with exit status 2 and no partial JSON output.
- Read-only guarantee: the library function `scan()` calls only `os.stat(..., follow_symlinks=False)`, `os.scandir()`, `os.path.isjunction()`, and read-only directory-entry methods.

## Python API

```python
from pathlint import lint_relative_path, scan

findings = lint_relative_path("docs/CON.txt/bad?.txt")
report = scan("some/directory", max_depth=2)
payload = report.to_dict()       # Same JSON structure as the CLI
print(report.summary())          # {"total": ..., "by_code": {...}}
```

- `lint_relative_path(relative_path: str) -> list[Finding]`.
- `find_case_collisions(names, directory="") -> list[Finding]`.
- `scan(root=".", max_depth=None) -> ScanReport`. `max_depth` must be `None` or a non-negative integer; invalid values raise `ValueError`, while an unavailable root or read failure raises `ScanError`.
- `Finding` and `ScanReport` are immutable data classes; `to_dict()` returns a dictionary with stable field order.

## Tests

Run from the project root:

```sh
python -B -m unittest discover -s tests -v
```

Tests use only the standard-library `unittest`, create temporary directories in the system temporary location, and remove their own temporary data during cleanup. Pure-function tests cover device names, invalid characters, trailing spaces/periods, empty segments, and length boundaries without relying on the file system being able to create those names. Real-directory tests cover clean nested directories, read-only snapshots, `--max-depth`, case collisions, skipping symlinks, and rejecting a symlink root. On case-insensitive file systems, creating a second spelling with different case triggers `SkipTest`; symlink tests are marked skip on systems without symlink support or permission. Directory-read failures are tested by injecting `PermissionError` with a mock, without requiring administrator privileges.

## Known boundaries

- Absolute paths, drive letters, UNC prefixes, and `..` path traversal are not checked; input is treated as a relative path.
- Only name portability is checked; Win32 long-path prefixes, total path-length limits, and file-system quotas are outside the check.
- `lint_relative_path` does not provide or perform rename fixes.

## License

MIT; see `LICENSE`.
