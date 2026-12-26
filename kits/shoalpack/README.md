<img src="./docs/duyu-cover.webp" width="100%" alt="Source bundles">

# ShoalPack

[简体中文](README.zh-CN.md)　·　**[Sixty-second tour](#start-here)**　·　[All projects](https://github.com/duyuuu2159/duyuuu2159/blob/main/PROJECTS.md)

Run the commands below from **kits/shoalpack/** in the collection.

Python 3.11+ · MIT · No runtime packages

Hand over a collection of repositories without asking the recipient to reconstruct a build environment or follow thirty links. ShoalPack packs **committed source snapshots**, preserves their license files, and builds a small, searchable offline shelf. A reviewer can see changed files between deliveries without unpacking either one.

![An index generated from thirty local archives](docs/desktop-en.png)

<a name="start-here"></a>

## Sixty-second tour

Append `--lang zh` to a subcommand for a Chinese summary on stderr. Standard output remains UTF-8 JSON. The summary counts projects with a Chinese README; it does not evaluate translation quality.

From this source directory, install in an environment of your choice. Building the wheel requires setuptools 77 or newer. With a supplied wheel use `python -m pip install --no-index path/to/the.whl` instead. The commands below also work with `python shoalpack.pyz` in place of `shoalpack`.

```sh
python -m pip install .
shoalpack demo -o pocket.zip
shoalpack verify pocket.zip
python -m zipfile -e pocket.zip pocket
python pocket/sources/minute-dial/dial.py 3672
# 1:01:12
```

Open `pocket/index.html` locally. Search by name or commit with `/`, reset with Escape, sort by size or file count, and switch languages without a server. The small example programs are bundled as source text. Their Git commit IDs are reproduced from scratch in [test_demo.py](tests/test_demo.py); the demo itself needs no Git. Use a fresh directory for extraction and only run code you trust.

## Real releases

```sh
shoalpack take ../artist-tools --name brushes -o brushes.zip
shoalpack take ../sound-lab --name synth -o synth.zip
shoalpack pack brushes.zip synth.zip --title "Studio handoff" -o studio.zip
shoalpack verify studio.zip
shoalpack diff previous.zip studio.zip
```

- `take` needs a trusted, fully present local Git checkout and Git with `ls-tree --format`. It pins HEAD once, exports the commit, respects `export-ignore` and skips staged, unstaged and untracked edits. Submodules are refused. It does not fetch missing project data for you. Review custom Git filters in the checkout.
- `pack` accepts one or more ZIPs from `take` or `git archive --format=zip --prefix=brushes/ -o brushes.zip HEAD`. A single portable project folder must contain nonempty `README.md` and `LICENSE` files. Each input ZIP comment must be the full lower-case 40- or 64-digit hex commit ID. Project names start with an ASCII letter or digit and then allow letters, digits, dots, dashes and underscores (64 characters total).
- `verify` reconstructs the metadata, navigation and checksums from the source entries. Add `--expect` followed by the full 64-character SHA-256 from an independent, trusted channel to check the whole ZIP. **Checksums and ZIP comments are not signatures.** Verification does not prove authorship, permission to publish or the absence of private data.
- `diff` verifies both bundles and compares project IDs, file paths, bytes and executable flags. Renaming only the collection does not count as a source change. A move is a removal and an addition.
- Successful operations emit UTF-8 JSON. Status 0 means success or identical sources, 1 means a difference was found, 2 is invalid input or an operational error. Outputs must be new ZIP names in existing directories on filesystems supporting hard links; publishing is atomic and never replaces an existing path.

## Format and limits

```text
index.html          Self-contained bilingual catalog
README.md           Markdown fallback
MANIFEST.json       Project metadata and SHA-256 for every source file
SHA256SUMS          Sorted checksums of everything except itself
sources/<name>/     Source bytes, not nested ZIPs
```

Names are NFC, case-colliding entries are rejected, and executable bits become 0755 or 0644. Directory entries, timestamps, other permissions and Git history are not carried over. Only stored or DEFLATE entries are supported. No links, encrypted entries, filesystem device names, `.git`, `.env`, `.venv`, `__pycache__` or `node_modules`. This is a portability policy, not a secret scanner. Check the files yourself before sharing.

At most 160 projects, 20,000 output files including metadata, 32 MiB per entry, 160 MiB expanded in total; each input ZIP is limited to 176 MiB on disk and 25,000 entries. Paths are at most 220 characters including `sources/`; components are at most 160 UTF-8 bytes. The tool holds data in memory. It rebuilds the bundle with a fixed timestamp and sorted paths. Identical inputs and title produce identical bytes on the same Python/zlib toolchain; changing either toolchain can change compression. The generated index is part of the format: use the corresponding release to verify older collections.

## Develop

```sh
python -m unittest discover -s tests -v
python -m zipapp src -m "shoalpack.cli:main" -o shoalpack.pyz -c
```

Run tests after installation with Git available. The optional `node tests/browser.cjs pocket .qa` suite needs Playwright Core and Chromium (point `BROWSER_EXE` to its executable). It checks all local links, keyboard, sorting, two languages and 19 viewport widths without HTTP. [Mobile preview](docs/phone-en.png).

MIT. Projects in your collection keep their own licenses.

---

Explore next　·　[RepoMeter](https://github.com/duyuuu2159/opensource-lab/tree/main/kits/repometer) — Size budgets
