<div align="center">

# qbdbcleaner

**qBittorrent fastresume SQLite database cleaner**

[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](LICENSE)
![Version](https://img.shields.io/badge/version-0.6.0.18-green.svg)
[![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey.svg)](#)

Compact qBittorrent's `torrents.db` and reclaim unused SQLite pages without
removing the active torrent list.

</div>

---

## What it does

- Finds the database beside the cleaner and in the standard qBittorrent profile locations.
- Always asks which database to process, even when only one is found.
- Checks whether qBittorrent is running before touching its active profile database. A separate copy beside the cleaner can be processed independently.
- Checks disk space before creating a backup and waits for a recheck if space is insufficient.
- Creates a consistent SQLite backup **beside the selected database**.
- Runs SQLite `VACUUM`, verifies database integrity, and reports the before/after sizes and reclaimed space.
- Lets you keep or delete the backup. The “always” and “never” choices can be remembered.
- Uses a single-instance lock to prevent concurrent runs.

The cleaner does not delete torrent records. It compacts the selected SQLite database to reclaim unused pages.

## Download

Download a platform package from [GitHub Releases](https://github.com/usc-projects/qbdbcleaner/releases).

| Platform | Architecture | Package |
|---|---|---|
| Windows | x64 | `qbdbcleaner-v0.6.0.18-win-x64.zip` |
| Windows | ARM64 | `qbdbcleaner-v0.6.0.18-win-arm64.zip` |
| Linux | x64 | `qbdbcleaner-v0.6.0.18-linux-x64.zip` |
| macOS | x64 (Intel) | `qbdbcleaner-v0.6.0.18-mac-x64.zip` |
| macOS | ARM64 (Apple Silicon) | `qbdbcleaner-v0.6.0.18-mac-arm64.zip` |

Each archive contains the single executable. On first launch, Nuitka keeps its extracted runtime files in `bin`; settings and the single-instance lock are stored in `data`. Database backups remain alongside the selected database.

## Build from source

Requirements: Python 3.14 or newer and Poetry.

```bash
poetry install
poetry run python -m unittest -v
poetry run python -m nuitka --onefile --onefile-cache-mode=cached \
    --onefile-tempdir-spec="{PROGRAM_DIR}/bin" \
    --assume-yes-for-downloads \
    --output-filename=qbdbcleaner qbdbcleaner.py
```

On Windows, add `--windows-console-mode=force` and use the output name
`qbdbcleaner.exe`.

## Continuous integration and releases

Every push to `master` and every pull request runs the same cross-platform
test suite and a Nuitka onefile build check on Windows, Linux, and macOS.
To publish a release, push a tag matching the four-part value in `VERSION`,
for example `v0.6.0.18`. The same workflow then builds and uploads all five
platform packages after the test matrix succeeds.

The version format is `MAJOR.MINOR.REVISION.BUILD`. The first three components
are mirrored in `pyproject.toml`; the fourth is the release build number.

## Authors

- ChatGPT (OpenAI)
- Flint 1.1 (Recursive)

## License

GNU General Public License v3.0 or later. See [LICENSE](LICENSE).
