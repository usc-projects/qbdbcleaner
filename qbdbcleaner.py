#!/usr/bin/env python3
# qBittorrent SQLite database cleaner
# Run only while qBittorrent is completely closed.

from __future__ import annotations

import json
import shutil
import sqlite3
import sys
from contextlib import closing
from datetime import datetime
from pathlib import Path


DB_NAME = "torrents.db"
CONFIG_NAME = "qbdbcleaner.json"

# Languages offered on first run (basic languages).
LANGUAGE_CHOICES = [
    "English", "Russian", "German", "French", "Spanish", "Italian",
    "Portuguese", "Chinese (Simplified)", "Chinese (Traditional)",
    "Japanese", "Korean", "Arabic", "Hindi", "Dutch", "Polish",
    "Turkish", "Swedish", "Ukrainian", "Czech", "Greek",
]

# Codes used in the JSON config and in TRANSLATIONS keys.
LANGUAGE_CODES = [
    "en", "ru", "de", "fr", "es", "it", "pt", "zh-CN", "zh-TW",
    "ja", "ko", "ar", "hi", "nl", "pl", "tr", "sv", "uk", "cs", "el",
]

TRANSLATIONS = {
    "en": {
        "run_only_while_qbittorrent_closed":
            "Run only while qBittorrent is completely closed.",
        "database_not_found": "Database not found.",
        "qbittorrent_running":
            "qBittorrent is running. Close it and try again.",
        "backup_created": "Backup created: {path}",
        "clean_complete": "Clean complete.",
        "delete_backup_prompt":
            "Delete backup? (y)es / (n)o / (a)lways / (x)never",
    },
    "ru": {
        "run_only_while_qbittorrent_closed":
            "Запускайте программу только при полном закрытом qBittorrent.",
        "database_not_found": "База данных не найдена.",
        "qbittorrent_running":
            "qBittorrent запущен. Закройте его и попробуйте снова.",
        "backup_created": "Бэкап создан: {path}",
        "clean_complete": "Очистка завершена.",
        "delete_backup_prompt":
            "Удалить бэкап? (y)es / (n)o / (a)lways / (x)never",
    },
}

TRANSLATION_FALLBACK = "en"


def app_folder() -> Path:
    # When compiled with Nuitka, use the folder containing the EXE.
    ...


def find_database() -> Path | None:
    ...


def qbittorrent_is_running() -> bool:
    ...


def human_size(value: float) -> str:
    ...


def integrity_check(connection: sqlite3.Connection) -> None:
    ...


def clean_database(db_path: Path) -> tuple[int, int, Path | None]:
    ...


def wait_for_key() -> None:
    ...


# --- configuration and localization ---


def config_path() -> Path:
    return Path(__file__).resolve().parent / CONFIG_NAME


def load_config() -> dict:
    path = config_path()
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            pass
    return {}


def save_config(config: dict) -> None:
    path = config_path()
    path.write_text(
        json.dumps(config, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def select_language() -> str:
    config = load_config()
    lang = config.get("language")
    if lang in TRANSLATIONS:
        return lang

    print("Choose language:")
    for i, name in enumerate(LANGUAGE_CHOICES, start=1):
        print(f"{i}. {name}")
    while True:
        raw = input("Language: ").strip()
        if raw == "":
            lang = TRANSLATION_FALLBACK
            break
        try:
            choice = int(raw)
        except ValueError:
            print("Invalid choice.")
            continue
        if 1 <= choice <= len(LANGUAGE_CHOICES):
            lang = LANGUAGE_CODES[choice - 1]
            break
    config["language"] = lang
    save_config(config)
    return lang


def translate(key: str) -> str:
    lang = load_config().get("language", TRANSLATION_FALLBACK)
    messages = TRANSLATIONS.get(lang)
    if messages and key in messages:
        return messages[key]
    return TRANSLATIONS[TRANSLATION_FALLBACK][key]


# --- backup ---


def create_backup(db_path: Path) -> Path:
    backup = db_path.with_name(db_path.stem + ".backup")
    shutil.copy2(db_path, backup)
    return backup


def confirm_remove_backup(backup: Path) -> bool:
    while True:
        try:
            answer = input(
                "Delete backup? (y)es / (n)o / (a)lways / (x)never: "
            ).strip().lower()
        except EOFError:
            return False
        if answer in ("y", "yes"):
            return True
        if answer in ("n", "no", "x", "never"):
            return False
        if answer in ("a", "always"):
            return True
        print("Invalid option.")


def remove_backup(backup: Path) -> None:
    try:
        import send2trash
        send2trash.send2trash(str(backup))
    except ImportError:
        backup.unlink(missing_ok=True)


def main() -> int:
    select_language()

    if qbittorrent_is_running():
        print(translate("qbittorrent_running"))
        return 1

    db_path = find_database()
    if db_path is None:
        print(translate("database_not_found"))
        return 1

    backup = create_backup(db_path)
    print(translate("backup_created").format(path=backup))

    clean_database(db_path)

    if confirm_remove_backup(backup):
        remove_backup(backup)

    print(translate("clean_complete"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
