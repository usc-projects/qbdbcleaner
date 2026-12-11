# qBittorrent Database Cleaner

## Project Status

This repository contains a QtTorrent SQLite database cleaner. The tool
inspects and cleans the SQLite database used by qBittorrent; it must only be
run while qBittorrent is completely closed.

The project is Python and is packaged with Nuitka into a Windows executable
(`qbdbcleaner.exe`).

## Build

The build is defined in [`.github/workflows/build.yml`](.github/workflows/build.yml)
(GitHub Actions, manual dispatch only). It installs Nuitka and builds
`qbdbcleaner.exe` from `qbdbcleaner.py`.

Local build with the Poetry environment (Linux):

```bash
poetry install
poetry run python -m nuitka --onefile qbdbcleaner.py
```
