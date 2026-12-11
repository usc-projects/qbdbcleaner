<div align="center">

# qBittorrent Database Cleaner

**A qBittorrent SQLite database cleaner written in Python.**

[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](LICENSE)
![Version](https://img.shields.io/badge/version-0.1.1.1-green.svg)
[![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey.svg)](#)

The tool inspects the qBittorrent resume-data SQLite database and reclaims
unused pages by compacting the database. Deleting torrents from qBittorrent
removes their records from the database logically, but the old page contents
can remain recoverable in the database file.

</div>

---

## Status

A simple utility with minimal functionality. Active development is not
planned.

## Installation

Prebuilt packages are generated on demand for these native targets:
<pre>
| Platform | CPU architecture    | Package                       |
| Linux    | x86_64              | `qbdbcleaner-linux-x64`      |
| Windows  | x86_64              | `qbdbcleaner-windows-x64.exe` |
| Windows  | ARM64               | `qbdbcleaner-windows-arm64.exe` |
| macOS    | Intel x86_64        | `qbdbcleaner-macos-x64`      |
| macOS    | Apple Silicon ARM64 | `qbdbcleaner-macos-arm64`    |
</pre>

## Build from source

The project is Python and uses [Nuitka](https://nuitka.readthedocs.io/) to
produce standalone executables. Install Nuitka first:

```bash
python -m pip install nuitka
```

On Windows (PowerShell):

```powershell
python -m nuitka --onefile --windows-console-mode=force --assume-yes-for-downloads --output-filename=qbdbcleaner.exe qbdbcleaner.py
```

On macOS / Linux:

```bash
python -m nuitka --onefile --assume-yes-for-downloads --output-filename=qbdbcleaner qbdbcleaner.py
```

With the Poetry environment:

```bash
poetry install
poetry run python -m nuitka --onefile --output-filename=qbdbcleaner qbdbcleaner.py
```

## Backup

A backup of the database is created before cleaning. After the clean
finishes, the program asks whether to delete the backup: `(y)es`,
`(n)o`, `(a)lways`, or `(x)never`.

## Localization

The program communicates with the user in English by default. On the first
run it asks which language to use; the choice is stored in a simple JSON
config (`qbdbcleaner.json`) in the application folder, so the prompt is not
repeated.

## Authors

- Peter <peter.solvert@gmail.com>
- Flint (OpenCode), AI agent

## License

qBittorrent Database Cleaner is free software, licensed under the **GNU
General Public License v3.0 or later**. See [`LICENSE`](LICENSE).
