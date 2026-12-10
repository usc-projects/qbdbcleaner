#!/usr/bin/env python3
# qBittorrent SQLite database cleaner
# Run only while qBittorrent is completely closed.

from __future__ import annotations

import os
import sqlite3
from contextlib import closing
import sys
from datetime import datetime
from pathlib import Path


DB_NAME = "torrents.db"


def app_folder() -> Path:
    # When compiled with Nuitka, use the folder containing the EXE.
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def find_database() -> Path | None:
    candidates = [
        app_folder() / DB_NAME,
    ]

    local = os.environ.get("LOCALAPPDATA")
    roaming = os.environ.get("APPDATA")

    if local:
        candidates.extend([
            Path(local) / "qBittorrent" / DB_NAME,
            Path(local) / "qBittorrent" / "qBittorrent-data" / DB_NAME,
        ])
    if roaming:
        candidates.extend([
            Path(roaming) / "qBittorrent" / DB_NAME,
            Path(roaming) / "qBittorrent" / "qBittorrent-data" / DB_NAME,
        ])

    seen = set()
    for candidate in candidates:
        key = str(candidate).casefold()
        if key not in seen:
            seen.add(key)
            if candidate.is_file():
                return candidate.resolve()
    return None


def qbittorrent_is_running() -> bool:
    if os.name != "nt":
        return False
    import subprocess

    try:
        result = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq qbittorrent.exe", "/NH"],
            capture_output=True,
            text=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            timeout=10,
        )
        output = (result.stdout or "").casefold()
        return "qbittorrent.exe" in output
    except Exception:
        # If process state cannot be checked, SQLite's own locking is still
        # active, but we fail safe rather than risk modifying a live database.
        return True


def human_size(value: int) -> str:
    amount = float(value)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if amount < 1024 or unit == "TB":
            if unit == "B":
                return f"{int(amount)} {unit}"
            return f"{amount:.2f} {unit}"
        amount /= 1024
    return f"{value} B"


def integrity_check(connection: sqlite3.Connection) -> None:
    result = connection.execute("PRAGMA integrity_check").fetchone()
    if not result or result[0] != "ok":
        detail = result[0] if result else "no result"
        raise RuntimeError(f"SQLite integrity check failed: {detail}")


def clean_database(db_path: Path) -> tuple[int, int, Path | None]:
    original_size = db_path.stat().st_size
    backup_path = None

    # Open the database normally (not immutable/read-only), so SQLite can
    # correctly account for any existing journal/WAL state.
    with closing(sqlite3.connect(str(db_path), timeout=30)) as connection:
        connection.execute("PRAGMA busy_timeout = 30000")
        integrity_check(connection)

        page_size = int(connection.execute("PRAGMA page_size").fetchone()[0])
        free_pages_before = int(
            connection.execute("PRAGMA freelist_count").fetchone()[0]
        )

        if free_pages_before == 0:
            return 0, 0, None

        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        backup_path = db_path.with_name(f"{db_path.stem}.backup_{stamp}{db_path.suffix}")

        # SQLite's backup API produces a consistent backup, including any
        # committed data that may currently reside in a WAL file.
        with closing(sqlite3.connect(str(backup_path))) as backup:
            connection.backup(backup)

        # If WAL mode is enabled, checkpoint committed changes before
        # rebuilding the database.
        journal_mode = connection.execute("PRAGMA journal_mode").fetchone()[0]
        if str(journal_mode).lower() == "wal":
            connection.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()

        connection.execute("VACUUM")
        integrity_check(connection)

        free_pages_after = int(
            connection.execute("PRAGMA freelist_count").fetchone()[0]
        )

    new_size = db_path.stat().st_size
    reclaimed_pages = max(0, free_pages_before - free_pages_after)
    reduced_bytes = max(0, original_size - new_size)

    # page_size is queried for clarity/validation; the actual size reduction
    # is measured from the database file itself.
    _ = page_size
    return reclaimed_pages, reduced_bytes, backup_path


def wait_for_key() -> None:
    print()
    print("Press any key to close...")
    if os.name == "nt":
        try:
            import msvcrt
            msvcrt.getch()
            return
        except Exception:
            pass
    try:
        input()
    except EOFError:
        pass


def main() -> int:
    print("qbdbcleaner 0.1")
    print("---------------")

    db_path = find_database()
    if db_path is None:
        print(f"Database not found: {DB_NAME}")
        print("Place this program next to the database or use the standard qBittorrent data folder.")
        wait_for_key()
        return 1

    print(f"Database: {db_path}")

    if qbittorrent_is_running():
        print()
        print("ERROR: qBittorrent appears to be running.")
        print("Close qBittorrent completely (including its tray process) and run this tool again.")
        wait_for_key()
        return 2

    try:
        reclaimed_pages, reduced_bytes, backup_path = clean_database(db_path)
        print()
        print("qBittorrent database cleaned")
        print(f"Удалено мусорных энтри (освобождённых SQLite-страниц): {reclaimed_pages}")
        print(f"База стала меньше на: {human_size(reduced_bytes)}")
        if backup_path:
            print(f"Резервная копия: {backup_path}")
        else:
            print("Свободных страниц не обнаружено; перестроение базы не потребовалось.")
        print()
        print("Примечание: SQLite сообщает число свободных страниц, а не точное число")
        print("ранее удалённых строк/записей. VACUUM удаляет свободные страницы из файла.")
        wait_for_key()
        return 0
    except Exception as exc:
        print()
        print(f"ОШИБКА: {exc}")
        print("Исходная база не должна использоваться, пока не выяснена причина ошибки.")
        wait_for_key()
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
