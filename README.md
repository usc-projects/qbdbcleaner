<div align="center">

# qbdbcleaner

**A qBittorrent SQLite database cleaner written in Python.**

[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](LICENSE)
![Version](https://img.shields.io/badge/version-0.5.0.13-green.svg)
[![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey.svg)](#)

The tool inspects the qBittorrent resume-data SQLite database and reclaims
unused pages by compacting the database. Deleting torrents from qBittorrent
removes their records from the database logically, but the old page contents
can remain recoverable in the database file.

</div>

---

## Status

A simple utility with minimal functionality.
Active development is not planned.

## Installation

Prebuilt packages are generated on demand for these native targets. Each download is a ZIP archive containing the platform executable. GitHub automatically provides source code archives in ZIP and TAR.GZ formats.
<pre>
| Platform | CPU architecture    | Package                         |
| Linux    | x86_64              | `qbdbcleaner-linux-x64.zip`     |
| Windows  | x86_64              | `qbdbcleaner-windows-x64.zip`   |
| Windows  | ARM64               | `qbdbcleaner-windows-arm64.zip` |
| macOS    | Intel x86_64        | `qbdbcleaner-macos-x64.zip`     |
| macOS    | Apple Silicon ARM64 | `qbdbcleaner-macos-arm64.zip`   |
</pre>

## Build from source

The project uses [Nuitka](https://nuitka.readthedocs.io/)
to produce a single executable with a persistent extraction cache. The EXE stays
in the application root, Nuitka components are cached in `bin`, and the
configuration is stored in `data/qbdbcleaner.json`. Database backups are kept
beside the database being cleaned. Only one application instance may run at a time.

Install Nuitka first:

```bash
python -m pip install nuitka
```

On Windows (PowerShell):

```powershell
python -m nuitka --onefile --onefile-cache-mode=cached `
    --onefile-tempdir-spec="{PROGRAM_DIR}/bin" `
    --windows-console-mode=force `
    --assume-yes-for-downloads `
    --output-filename=qbdbcleaner.exe qbdbcleaner.py
```

On macOS / Linux:

```bash
python -m nuitka --onefile --onefile-cache-mode=cached \
    --onefile-tempdir-spec="{PROGRAM_DIR}/bin" \
    --assume-yes-for-downloads \
    --output-filename=qbdbcleaner qbdbcleaner.py
```

With the Poetry environment:

```bash
poetry install
poetry run python -m nuitka --onefile --onefile-cache-mode=cached \
    --onefile-tempdir-spec="{PROGRAM_DIR}/bin" \
    --output-filename=qbdbcleaner qbdbcleaner.py
```

## Localization

The program communicates with the user in English by default. On the first
run it asks which language to use; the choice is stored in a simple JSON
config (`data/qbdbcleaner.json`) beside the executable, so the prompt is not
repeated. Existing root-level configuration files are migrated automatically.

## Authors

- ChatGPT (OpenAI)
- Flint 1.1 (Recursive)

## License

qbdbcleaner is free software, licensed under the **GNU
General Public License v3.0 or later**. See [`LICENSE`](LICENSE).
