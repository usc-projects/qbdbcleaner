#!/usr/bin/env python3
# qBittorrent SQLite database cleaner
# Run only while qBittorrent is completely closed.

from __future__ import annotations

import errno
import json
import os
import shutil
import sqlite3
import sys
import time
import unicodedata
from contextlib import closing
from datetime import datetime
from pathlib import Path


DB_NAME = "torrents.db"
CONFIG_NAME = "qbdbcleaner.json"
LOCK_NAME = "qbdbcleaner.lock"
LOCK_REGION_OFFSET = 256
APP_VERSION = "0.6.0.16"
MAX_MENU_WIDTH = 100

_INSTANCE_LOCK_HANDLE = None

# Languages offered on first run (basic languages), English first.
# Each entry: (language code, native name).
LANGUAGE_CHOICES = [
    ("en", "English"),
    ("ru", "Русский"),
    ("de", "Deutsch"),
    ("fr", "Français"),
    ("es", "Español"),
    ("it", "Italiano"),
    ("pt", "Português"),
    ("zh", "中文 (简体)"),
    ("zt", "中文 (繁體)"),
    ("ja", "日本語"),
    ("ko", "한국어"),
    ("ar", "العربية"),
    ("hi", "हिन्दी"),
    ("nl", "Nederlands"),
    ("pl", "Polski"),
    ("tr", "Türkçe"),
    ("sv", "Svenska"),
    ("uk", "Українська"),
    ("cs", "Čeština"),
    ("el", "Ελληνικά"),
]

TRANSLATIONS = {
    "en": {
        "run_only_while_qbittorrent_closed":
            "Run only while qBittorrent is completely closed.",
        "database_not_found": "Database not found.",
        "qbittorrent_running":
            "qBittorrent is running. Close it and try again.",
        "qbittorrent_check_failed":
            "Unable to determine whether qBittorrent is running.",
        "backup_created": "Backup created: {path}",
        "clean_complete": "Clean complete.",
        "clean_failed": "Cleaning failed; the backup was kept.",
        "language_not_saved": "Could not save the language setting.",
        "instance_already_running": "Another instance is already running (PID: {pid}).",
        "instance_lock_failed": "Unable to create or acquire the application lock.",
        "delete_backup_prompt":
            "\nDelete backup? (Move to Recycle Bin if possible)",
        "stage_language": "Choose language",
        "stage_search": "Searching for qBittorrent databases... Please wait.",
        "stage_found": "Found databases: {count}",
        "stage_choose": "Choose the database to clean:",
        "stage_hint": "Use arrow keys to move, Enter to confirm, Esc to exit.",
        "stage_qb_running": "qBittorrent is running. The active database cannot be modified.",
        "stage_qb_close": "Close qBittorrent, then choose the database again.",
        "stage_check_space": "Checking available disk space...",
        "stage_no_space": "Not enough free disk space for backup and database compaction.",
        "stage_space_values": "Database footprint: {database}; available: {available}.",
        "stage_space_required": "Required free space (backup + compaction + safety margin): {required}.",
        "stage_space_retry": "Free up disk space, then press Enter to check again. Press Esc to exit.",
        "stage_space_input": "Press Enter to check again, or type esc to exit: ",
        "stage_space_cancelled": "Operation cancelled. No backup was created.",
        "stage_required": "Estimated space required: {size}",
        "stage_backup": "Creating database backup...",
        "stage_backup_progress": "Pages copied: {done}/{total} ({percent:.1f}%)",
        "stage_backup_done": "Backup created:",
        "stage_backup_location": "Backup file: {path}",
        "stage_cleaning": "Cleaning the database. Please wait.",
        "stage_cleaning_activity": "SQLite VACUUM is running...",
        "stage_cleaned": "Database cleaned successfully.",
        "stage_before": "Before: {size}",
        "stage_after": "After: {size}",
        "stage_freed": "Space reclaimed: {size}",
        "stage_delete_backup": "Delete backup? (Move to Recycle Bin if possible)",
        "stage_backup_deleted": "Backup deleted.",
        "stage_backup_kept": "Backup kept: {path}",
        "stage_cancelled": "Operation cancelled.",
        "stage_finished": "Work completed.",
        "stage_error": "An error occurred:",
        "stage_continue": "Press Enter to continue to backup options, or Esc to exit and keep the backup.",
        "stage_continue_input": "Press Enter to continue, or Esc to exit and keep the backup: "
    },
    "ru": {
        "run_only_while_qbittorrent_closed":
            "Запускайте программу только при полном закрытом qBittorrent.",
        "database_not_found": "База данных не найдена.",
        "qbittorrent_running":
            "qBittorrent запущен. Закройте его и попробуйте снова.",
        "backup_created": "Бэкап создан: {path}",
        "instance_already_running": "Программа уже запущена (PID: {pid}).",
        "instance_lock_failed": "Не удалось создать или получить блокировку программы.",
        "clean_complete": "Очистка завершена.",
        "delete_backup_prompt":
            "\nУдалить резервную копию? (по возможности переместить в корзину)",
        "stage_language": "Выберите язык",
        "stage_search": "Ищем базы данных qBittorrent... Пожалуйста, подождите.",
        "stage_found": "Найдено баз данных: {count}",
        "stage_choose": "Выберите базу для очистки:",
        "stage_hint": "Стрелки — выбор, Enter — подтвердить, Esc — выход.",
        "stage_qb_running": "qBittorrent запущен. Работа с активной базой невозможна.",
        "stage_qb_close": "Завершите qBittorrent, затем выберите базу снова.",
        "stage_check_space": "Проверяем свободное место перед созданием резервной копии...",
        "stage_no_space": "Недостаточно свободного места для резервной копии и очистки базы.",
        "stage_space_values": "Размер базы с WAL: {database}; свободно: {available}.",
        "stage_space_required": "Требуется свободного места (бэкап + очистка + запас): {required}.",
        "stage_space_retry": "Освободите место и нажмите Enter для повторной проверки. Esc — выход.",
        "stage_space_input": "Enter — повторить проверку; введите esc для выхода: ",
        "stage_space_cancelled": "Работа отменена. Резервная копия не создавалась.",
        "stage_required": "Примерно требуется: {size}",
        "stage_backup": "Создаём резервную копию базы данных...",
        "stage_backup_progress": "Скопировано страниц: {done}/{total} ({percent:.1f}%)",
        "stage_backup_done": "Резервная копия создана:",
        "stage_backup_location": "Файл резервной копии: {path}",
        "stage_cleaning": "Очищаем базу данных. Пожалуйста, подождите.",
        "stage_cleaning_activity": "Выполняется SQLite VACUUM...",
        "stage_cleaned": "База данных успешно очищена.",
        "stage_before": "До: {size}",
        "stage_after": "После: {size}",
        "stage_freed": "Освобождено: {size}",
        "stage_delete_backup": "Удалить резервную копию? (Переместить в корзину, если возможно)",
        "stage_backup_deleted": "Резервная копия удалена.",
        "stage_backup_kept": "Резервная копия оставлена: {path}",
        "stage_cancelled": "Работа отменена.",
        "stage_finished": "Работа программы завершена.",
        "stage_error": "Произошла ошибка:",
        "stage_continue": "Нажмите Enter, чтобы перейти к вопросу о резервной копии, или Esc, чтобы выйти и оставить её.",
        "stage_continue_input": "Enter — продолжить; Esc — выйти и оставить резервную копию: "
    },
    "de": {
        "run_only_while_qbittorrent_closed":
            "Führen Sie das Programm nur aus, wenn qBittorrent vollständig geschlossen ist.",
        "database_not_found": "Datenbank nicht gefunden.",
        "qbittorrent_running":
            "qBittorrent läuft. Schließen Sie es und versuchen Sie es erneut.",
        "backup_created": "Backup erstellt: {path}",
        "clean_complete": "Aufräumen abgeschlossen.",
        "delete_backup_prompt":
            "Backup löschen?",
    },
    "fr": {
        "run_only_while_qbittorrent_closed":
            "Exécutez le programme uniquement lorsque qBittorrent est complètement fermé.",
        "database_not_found": "Base de données introuvable.",
        "qbittorrent_running":
            "qBittorrent est en cours d'exécution. Fermez-le et réessayez.",
        "backup_created": "Sauvegarde créée : {path}",
        "clean_complete": "Nettoyage terminé.",
        "delete_backup_prompt":
            "Supprimer la sauvegarde ?",
    },
    "es": {
        "run_only_while_qbittorrent_closed":
            "Ejecute el programa solo cuando qBittorrent esté completamente cerrado.",
        "database_not_found": "No se encontró la base de datos.",
        "qbittorrent_running":
            "qBittorrent está en ejecución. Ciérrelo e inténtelo de nuevo.",
        "backup_created": "Copia de seguridad creada: {path}",
        "clean_complete": "Limpieza completada.",
        "delete_backup_prompt":
            "¿Eliminar la copia de seguridad?",
    },
    "it": {
        "run_only_while_qbittorrent_closed":
            "Eseguite il programma solo quando qBittorrent è completamente chiuso.",
        "database_not_found": "Database non trovata.",
        "qbittorrent_running":
            "qBittorrent è in esecuzione. Chiudilo e riprova.",
        "backup_created": "Backup creato: {path}",
        "clean_complete": "Pulizia completata.",
        "delete_backup_prompt":
            "Eliminare il backup?",
    },
    "pt": {
        "run_only_while_qbittorrent_closed":
            "Execute o programa apenas quando o qBittorrent estiver totalmente fechado.",
        "database_not_found": "Banco de dados não encontrado.",
        "qbittorrent_running":
            "qBittorrent está em execução. Feche-o e tente novamente.",
        "backup_created": "Backup criado: {path}",
        "clean_complete": "Limpeza concluída.",
        "delete_backup_prompt":
            "Excluir o backup?",
    },
    "zh": {
        "run_only_while_qbittorrent_closed":
            "仅在 qBittorrent 完全关闭时运行本程序。",
        "database_not_found": "未找到数据库。",
        "qbittorrent_running":
            "qBittorrent 正在运行。请关闭它并重试。",
        "backup_created": "已创建备份: {path}",
        "clean_complete": "清理完成。",
        "delete_backup_prompt":
            "删除备份？(y)es / (n)o / (a)lways / (x)never",
    },
    "zt": {
        "run_only_while_qbittorrent_closed":
            "僅在 qBittorrent 完全關閉時執行本程式。",
        "database_not_found": "未找到資料庫。",
        "qbittorrent_running":
            "qBittorrent 正在執行。請關閉它並重試。",
        "backup_created": "已建立備份: {path}",
        "clean_complete": "清理完成。",
        "delete_backup_prompt":
            "刪除備份？(y)es / (n)o / (a)lways / (x)never",
    },
    "ja": {
        "run_only_while_qbittorrent_closed":
            "qBittorrent が完全に閉じている場合のみ、このプログラムを実行してください。",
        "database_not_found": "データベースが見つかりません。",
        "qbittorrent_running":
            "qBittorrent が実行中です。閉じて再試行してください。",
        "backup_created": "バックアップを作成しました: {path}",
        "clean_complete": "クリーンアップ完了。",
        "delete_backup_prompt":
            "バックアップを削除しますか？(y)es / (n)o / (a)lways / (x)never",
    },
    "ko": {
        "run_only_while_qbittorrent_closed":
            "qBittorrent가 완전히 닫힌 경우에만 이 프로그램을 실행하세요.",
        "database_not_found": "데이터베이스를 찾을 수 없습니다.",
        "qbittorrent_running":
            "qBittorrent이 실행 중입니다. 닫고 다시 시도하세요.",
        "backup_created": "백업이 생성되었습니다: {path}",
        "clean_complete": "정리가 완료되었습니다.",
        "delete_backup_prompt":
            "백업을 삭제하시겠습니까?",
    },
    "ar": {
        "run_only_while_qbittorrent_closed":
            "قم بتشغيل البرنامج فقط عندما يكون qBittorrent مكتملاً مغلقاً.",
        "database_not_found": "لم يتم العثور على قاعدة البيانات.",
        "qbittorrent_running":
            "qBittorrent قيد التشغيل. أغلقه وإعادة المحاولة.",
        "backup_created": "تم إنشاء نسخة احتياطية: {path}",
        "clean_complete": "تم التنظيف.",
        "delete_backup_prompt":
            "هل تريد حذف النسخة الاحتياطية؟",
    },
    "hi": {
        "run_only_while_qbittorrent_closed":
            "qBittorrent पूरी तरह बंद होने पर ही यह प्रोग्राम चलाएँ।",
        "database_not_found": "डेटाबेस नहीं मिली।",
        "qbittorrent_running":
            "qBittorrent चल रहा है। इसे बंद करें और दोबारा प्रयास करें।",
        "backup_created": "बैकअप बन गया: {path}",
        "clean_complete": "साफ करना पूर्ण हुआ।",
        "delete_backup_prompt":
            "बैकअप हटाएँ?",
    },
    "nl": {
        "run_only_while_qbittorrent_closed":
            "Voer het programma alleen uit wanneer qBittorrent volledig is gesloten.",
        "database_not_found": "Database niet gevonden.",
        "qbittorrent_running":
            "qBittorrent draait. Sluit het en probeer het opnieuw.",
        "backup_created": "Backup aangemaakt: {path}",
        "clean_complete": "Opruimen voltooid.",
        "delete_backup_prompt":
            "Backup verwijderen?",
    },
    "pl": {
        "run_only_while_qbittorrent_closed":
            "Urucham program tylko wtedy, gdy qBittorrent jest w pełni zamknięty.",
        "database_not_found": "Nie znaleziono bazy danych.",
        "qbittorrent_running":
            "qBittorrent jest uruchamiony. Zamknij go i spróbuj ponownie.",
        "backup_created": "Utwórz backup: {path}",
        "clean_complete": "Czyszczenie zakończone.",
        "delete_backup_prompt":
            "Usuń backup?",
    },
    "tr": {
        "run_only_while_qbittorrent_closed":
            "qBittorrent tamam kapatıldığında yalnızca bu programı çalıştırın.",
        "database_not_found": "Veritaban bulunamadı.",
        "qbittorrent_running":
            "qBittorrent çalışıyor. Kapatın ve tekrar deneyin.",
        "backup_created": "Yedek oluşturuldu: {path}",
        "clean_complete": "Temizleme tamamlandı.",
        "delete_backup_prompt":
            "Yedek silinir mi?",
    },
    "sv": {
        "run_only_while_qbittorrent_closed":
            "Kör endast programmet när qBittorrent är helt stängd.",
        "database_not_found": "Databasen hittades inte.",
        "qbittorrent_running":
            "qBittorrent körs. Stäng det och försöj igen.",
        "backup_created": "Säkerhetskopier skapad: {path}",
        "clean_complete": "Rensningen klar.",
        "delete_backup_prompt":
            "Ta bort backupen?",
    },
    "uk": {
        "run_only_while_qbittorrent_closed":
            "Запускайте цю програму лише коли qBittorrent повнісно закритий.",
        "database_not_found": "База даних не знайдено.",
        "qbittorrent_running":
            "qBittorrent виконується. Закрийте його і спробуйте заново.",
        "backup_created": "Створено резервну копію: {path}",
        "clean_complete": "Очищення завершено.",
        "delete_backup_prompt":
            "Видалити резервну копію?",
    },
    "cs": {
        "run_only_while_qbittorrent_closed":
            "Spuštěte program pouze tehdy, když je qBittorrent zcela zavřený.",
        "database_not_found": "Databáze nebyl nalezen.",
        "qbittorrent_running":
            "qBittorrent běží. Zavřete ho a zkuste znovu.",
        "backup_created": "Záloha vytvořena: {path}",
        "clean_complete": "Úklid hotovný.",
        "delete_backup_prompt":
            "Opravdu smazat zálohu?",
    },
    "el": {
        "run_only_while_qbittorrent_closed":
            "Εκτελέστε το πρόγραμμα μόνο όταν το qBittorrent να είναι πλήρως κλειστό.",
        "database_not_found": "Δεν βρέθηκε βάση δεδομένων.",
        "qbittorrent_running":
            "Το qBittorrent εκτελείται. Κλείστε το και δοκιμάστε ξανά.",
        "backup_created": "Δημιουργήθηκε αντιγραφή: {path}",
        "clean_complete": "Καθαρισμός ολοκληρώθηκε.",
        "delete_backup_prompt":
            "Θα διαγράψω το backup;",
    },
}

TRANSLATION_FALLBACK = "en"

# Previous Chinese locale IDs are normalized for existing user configs.
LEGACY_LANGUAGE_CODES = {"zh-CN": "zh", "zh-TW": "zt"}

# Localized labels for the backup removal prompt (in selection order:
# delete / delete always / keep / keep always).
LANGUAGE_BACKUP_OPTIONS = {
    "en": ["Yes", "Yes, always", "No", "No, never"],
    "ru": ["Да", "Да, всегда", "Нет", "Нет, всегда"],
    "de": ["Ja", "Ja, immer", "Nein", "Nein, nie"],
    "fr": ["Oui", "Oui, toujours", "Non", "Non, jamais"],
    "es": ["Sí", "Sí, siempre", "No", "No, nunca"],
    "it": ["Sì", "Sì, sempre", "No", "No, mai"],
    "pt": ["Sim", "Sim, sempre", "Não", "Não, nunca"],
    "zh": ["是", "是，总是", "否", "否，从不"],
    "zt": ["是", "是，永遠", "否", "否，從不"],
    "ja": ["はい", "はい、常に", "いいえ", "いいえ、決して"],
    "ko": ["예", "예, 항상", "아니요", "아니요, 결코"],
    "ar": ["نعم", "نعم، دائمًا", "لا", "لا، أبدًا"],
    "hi": ["हाँ", "हाँ, हमेशा", "नहीं", "नहीं, कभी नहीं"],
    "nl": ["Ja", "Ja, altijd", "Nee", "Nee, nooit"],
    "pl": ["Tak", "Tak, zawsze", "Nie", "Nie, nigdy"],
    "tr": ["Evet", "Evet, her zaman", "Hayır", "Hayır, asla"],
    "sv": ["Ja", "Ja, alltid", "Nej", "Nej, aldrig"],
    "uk": ["Так", "Так, завжди", "Ні", "Ні, коли-небудь"],
    "cs": ["Ano", "Ano, vždy", "Ne", "Ne, nikdy"],
    "el": ["Ναι", "Ναι, πάντα", "Όχι", "Όχι, ποτέ"],
}


# --- application helpers ---


def app_folder() -> Path:
    """Return the directory containing the original executable or source file."""
    # Nuitka onefile's __file__ points into the unpacked cache. Its
    # containing_dir points to the directory containing the original EXE.
    compiled = globals().get("__compiled__")
    if compiled is not None:
        containing_dir = getattr(compiled, "containing_dir", None)
        if containing_dir:
            return Path(containing_dir).resolve()

    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def data_folder() -> Path:
    """Return the persistent user-data directory beside the executable."""
    return app_folder() / "data"


def qbittorrent_profile_database_paths() -> list[Path]:
    """Return current and legacy qBittorrent SQLite database locations."""
    home = Path.home()
    if sys.platform == "win32":
        local_app_data = os.environ.get("LOCALAPPDATA")
        base = Path(local_app_data) if local_app_data else home / "AppData" / "Local"
        profile = base / "qBittorrent"
        return [profile / DB_NAME, profile / "BT_backup" / DB_NAME]
    if sys.platform == "darwin":
        profile = home / "Library" / "Application Support" / "qBittorrent"
        return [profile / DB_NAME, profile / "BT_backup" / DB_NAME]
    if sys.platform.startswith("linux"):
        data_home = os.environ.get("XDG_DATA_HOME")
        base = (
            Path(data_home)
            if data_home and Path(data_home).is_absolute()
            else home / ".local" / "share"
        )
        profile = base / "qBittorrent"
        legacy_profile = base / "data" / "qBittorrent"
        return [
            profile / DB_NAME,
            profile / "BT_backup" / DB_NAME,
            legacy_profile / DB_NAME,
            legacy_profile / "BT_backup" / DB_NAME,
        ]
    return []


def qbittorrent_profile_database_path() -> Path | None:
    """Return the preferred profile path, choosing an existing file first."""
    candidates = qbittorrent_profile_database_paths()
    for candidate in candidates:
        try:
            if candidate.is_file():
                return candidate
        except OSError:
            pass
    return candidates[0] if candidates else None


def find_databases() -> list[Path]:
    """Find the app-local copy first, then all known qBittorrent profile paths."""
    candidates = [app_folder() / DB_NAME]
    candidates.extend(qbittorrent_profile_database_paths())
    found = []
    seen = set()
    for candidate in candidates:
        try:
            if candidate.is_file():
                resolved = candidate.resolve()
                if resolved not in seen:
                    found.append(resolved)
                    seen.add(resolved)
        except OSError:
            continue
    return found


def find_database() -> Path | None:
    """Backward-compatible helper returning the first discovered database."""
    databases = find_databases()
    return databases[0] if databases else None


def is_qbittorrent_profile_database(db_path: Path) -> bool:
    """Whether this path is one of qBittorrent's managed profile databases."""
    try:
        selected = db_path.resolve()
        return any(
            selected == candidate.resolve()
            for candidate in qbittorrent_profile_database_paths()
        )
    except OSError:
        return False


def select_database(databases: list[Path]) -> Path | None:
    """Return the only database or ask the user to choose among several."""
    if not databases:
        return None
    if len(databases) == 1:
        return databases[0]

    app_path = (app_folder() / DB_NAME).resolve()
    options = []
    for path in databases:
        try:
            is_app_database = path.resolve() == app_path
        except OSError:
            is_app_database = path == app_path
        location = "Application folder" if is_app_database else "qBittorrent profile"
        options.append(f"{location}: {path}")

    print("Multiple databases found. Select the one to clean:")
    try:
        index = choose_from_list(
            "Database:",
            options,
            initial=0,
            on_eof="cancel",
            numbered=True,
        )
    except SelectionCancelled:
        return None
    return databases[index]


def qbittorrent_is_running() -> bool:
    # Optional psutil check first.
    try:
        import psutil
    except ImportError:
        psutil = None
    if psutil is not None:
        try:
            for proc in psutil.process_iter(["name"]):
                try:
                    name = proc.info["name"] or ""
                except Exception:
                    continue
                if "qbittorrent" in name.lower():
                    return True
        except Exception:
            raise RuntimeError(
                "Unable to determine whether qBittorrent is running."
            )
        return False

    if sys.platform == "linux":
        import os

        try:
            pids = os.listdir("/proc")
        except OSError:
            raise RuntimeError(
                "Unable to determine whether qBittorrent is running."
            )
        for pid in pids:
            if not pid.isdigit():
                continue
            try:
                with open(f"/proc/{pid}/cmdline", "rb") as handle:
                    cmd = handle.read().decode(errors="ignore")
            except OSError:
                continue
            if "qbittorrent" in cmd.lower():
                return True
        return False

    # Windows / macOS: ask the OS.
    import subprocess

    try:
        if sys.platform == "win32":
            # tasklist uses the active Windows code page. Keep its output as
            # bytes so a non-UTF-8 locale cannot break process detection.
            proc = subprocess.run(
                ["tasklist"], capture_output=True, timeout=5
            )
            if proc.returncode != 0:
                raise RuntimeError(
                    "Unable to determine whether qBittorrent is running."
                )
            output = proc.stdout
            if isinstance(output, bytes):
                return b"qbittorrent" in output.lower()
            if isinstance(output, str):  # tolerate text-returning wrappers
                return "qbittorrent" in output.lower()
            raise RuntimeError(
                "Unable to determine whether qBittorrent is running."
            )
        proc = subprocess.run(
            ["pgrep", "-l", "qbittorrent"],
            capture_output=True,
            text=True,
            timeout=5,
        )
    except (OSError, subprocess.SubprocessError):
        raise RuntimeError(
            "Unable to determine whether qBittorrent is running."
        )
    if proc.returncode == 0:
        return True
    if proc.returncode == 1:
        return False
    raise RuntimeError(
        "Unable to determine whether qBittorrent is running."
    )


def human_size(value: int) -> str:
    size = float(value)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            if unit == "B":
                return f"{int(size)} B"
            return f"{size:.1f} {unit}"
        size /= 1024.0


def integrity_check(connection: sqlite3.Connection) -> None:
    rows = connection.execute("PRAGMA integrity_check").fetchall()
    results = [row[0] for row in rows]
    if any(result != "ok" for result in results):
        raise RuntimeError(f"Integrity check failed: {results}")


def database_needs_clean(db_path: Path) -> bool:
    with closing(sqlite3.connect(str(db_path), timeout=30)) as connection:
        connection.execute("PRAGMA busy_timeout = 30000")
        row = connection.execute("PRAGMA freelist_count").fetchone()
        return bool(row and row[0] > 0)


def clean_database(db_path: Path, progress=None) -> tuple[int, int, Path | None]:
    original_size = db_path.stat().st_size
    with closing(sqlite3.connect(str(db_path), timeout=30)) as connection:
        connection.execute("PRAGMA busy_timeout = 30000")
        integrity_check(connection)
        free_pages_before = int(connection.execute("PRAGMA freelist_count").fetchone()[0])
        if free_pages_before == 0:
            return 0, 0, None
        journal_mode = connection.execute("PRAGMA journal_mode").fetchone()[0]
        if str(journal_mode).lower() == "wal":
            connection.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()
        if progress:
            progress("running", None)
            connection.set_progress_handler(lambda: (progress("running", None) or 0), 10000)
        try:
            connection.execute("VACUUM")
        finally:
            connection.set_progress_handler(None, 0)
        integrity_check(connection)
        free_pages_after = int(connection.execute("PRAGMA freelist_count").fetchone()[0])
    new_size = db_path.stat().st_size
    reclaimed_pages = max(0, free_pages_before - free_pages_after)
    reduced_bytes = max(0, original_size - new_size)
    return reclaimed_pages, reduced_bytes, None


def wait_for_key() -> None:
    """Wait for one key on Windows or POSIX, restoring terminal state."""
    if sys.platform == "win32":
        import msvcrt
        msvcrt.getwch()
        return
    import termios
    import tty
    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    try:
        tty.setraw(fd)
        sys.stdin.read(1)
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)


def wait_for_enter_or_escape(prompt: str) -> bool:
    """Return True on Enter to recheck, False on Esc to exit.

    On a real terminal this reads a single key without echo. If raw mode is
    unavailable, it falls back to a text field: empty input means Enter and
    typing 'esc' means exit.
    """
    if sys.stdin.isatty() and sys.stdout.isatty():
        if sys.platform == "win32":
            try:
                import msvcrt
                while True:
                    key = msvcrt.getwch()
                    if key in ("\r", "\n"):
                        return True
                    if key in ("\x1b", "\x03"):
                        return False
            except (ImportError, OSError):
                pass
        else:
            try:
                import termios
                import tty
                fd = sys.stdin.fileno()
                old = termios.tcgetattr(fd)
                try:
                    tty.setraw(fd)
                    while True:
                        key = sys.stdin.read(1)
                        if key in ("\r", "\n"):
                            return True
                        if key in ("\x1b", "\x03"):
                            return False
                finally:
                    termios.tcsetattr(fd, termios.TCSADRAIN, old)
            except (ImportError, OSError, ValueError):
                pass

    fallback_tty = bool(sys.stdin.isatty() and sys.stdout.isatty())
    while True:
        try:
            if fallback_tty:
                sys.stdout.write("\x1b[?25h")
                sys.stdout.flush()
            answer = input(prompt).strip().lower()
        except (EOFError, KeyboardInterrupt):
            return False
        finally:
            if fallback_tty:
                sys.stdout.write("\x1b[?25l")
                sys.stdout.flush()
        if not answer:
            return True
        if answer in ("esc", "escape", "q", "quit"):
            return False


# --- configuration and localization ---


def config_path() -> Path:
    return data_folder() / CONFIG_NAME


def legacy_config_path() -> Path:
    """Return the pre-data-directory configuration path for migration."""
    return app_folder() / CONFIG_NAME


def load_config() -> dict:
    path = config_path()
    try:
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
        else:
            # Preserve settings created by versions that stored the config
            # beside the executable. Copy them into data on first read.
            legacy_path = legacy_config_path()
            if legacy_path == path or not legacy_path.exists():
                return {}
            data = json.loads(legacy_path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and save_config(data):
                # Remove the old root-level copy only after the new copy is safe.
                try:
                    legacy_path.unlink()
                except OSError:
                    pass
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return data


def save_config(config: dict) -> bool:
    try:
        path = config_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(config, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        return True
    except OSError:
        return False


class InstanceAlreadyRunning(Exception):
    """Raised when another process owns the application lock."""

    def __init__(self, pid: int | None = None):
        super().__init__("Another qbdbcleaner instance is already running.")
        self.pid = pid


def lock_path() -> Path:
    return data_folder() / LOCK_NAME


def _read_lock_pid(handle) -> int | None:
    try:
        handle.seek(0)
        value = handle.read(64).decode("ascii", errors="ignore").strip()
        pid = int(value)
        return pid if pid > 0 else None
    except (OSError, ValueError):
        return None


def acquire_instance_lock() -> None:
    """Acquire a non-blocking OS lock and save this process PID.

    The OS releases the lock automatically after a normal exit or a crash.
    The lock file remains as a small PID record and is overwritten by the
    next process that successfully acquires the lock.
    """
    global _INSTANCE_LOCK_HANDLE

    if _INSTANCE_LOCK_HANDLE is not None:
        return

    path = lock_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(str(path), os.O_CREAT | os.O_RDWR, 0o600)
    handle = os.fdopen(descriptor, "r+b", buffering=0)

    try:
        if sys.platform == "win32":
            import msvcrt

            try:
                # Keep the PID as plain text at the start of the file. The
                # lock region is reserved beyond the record's normal length.
                handle.seek(LOCK_REGION_OFFSET)
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as exc:
                raise InstanceAlreadyRunning(_read_lock_pid(handle)) from exc
        else:
            import fcntl

            try:
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise InstanceAlreadyRunning(_read_lock_pid(handle)) from exc
            except OSError as exc:
                lock_contention_codes = {
                    errno.EACCES,
                    errno.EAGAIN,
                    errno.EWOULDBLOCK,
                    getattr(errno, "EDEADLK", errno.EAGAIN),
                }
                if exc.errno in lock_contention_codes:
                    raise InstanceAlreadyRunning(_read_lock_pid(handle)) from exc
                raise

        handle.seek(0)
        handle.write(f"{os.getpid()}\n".encode("ascii"))
        handle.truncate()
        handle.flush()
        os.fsync(handle.fileno())
        _INSTANCE_LOCK_HANDLE = handle
    except Exception:
        handle.close()
        raise


def release_instance_lock() -> None:
    """Release the process lock while retaining the last PID for diagnostics."""
    global _INSTANCE_LOCK_HANDLE
    handle = _INSTANCE_LOCK_HANDLE
    _INSTANCE_LOCK_HANDLE = None
    if handle is None:
        return

    try:
        if sys.platform == "win32":
            import msvcrt

            handle.seek(LOCK_REGION_OFFSET)
            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl

            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
    except OSError:
        # Closing the handle also releases OS-managed locks.
        pass
    finally:
        handle.close()


class SelectionCancelled(Exception):
    """Raised when a menu selection is cancelled (Esc/Ctrl+C/EOF in cancel mode)."""


class TerminalSetupError(Exception):
    """Raised when the terminal cannot be switched to raw mode."""


def _menu_lines(
    title: str,
    options: list[str],
    current: int | None = None,
    numbered: bool = True,
) -> list[str]:
    lines = title.split("\n")
    for i, opt in enumerate(options, start=1):
        marker = ">" if current is not None and i - 1 == current else " "
        if numbered:
            lines.append(f"{marker} {i}. {opt}")
        else:
            lines.append(f"{marker} {opt}")
    lines.append("")
    lines.append(translate("stage_hint"))
    return lines


def _print_menu(
    title: str,
    options: list[str],
    current: int | None = None,
    numbered: bool = True,
) -> None:
    for line in _menu_lines(title, options, current, numbered):
        print(line)


def _display_width(value: str) -> int:
    """Return the approximate terminal-cell width of Unicode text."""
    width = 0
    for char in value:
        category = unicodedata.category(char)
        if category.startswith(("M", "C")):
            continue
        width += 2 if unicodedata.east_asian_width(char) in ("W", "F") else 1
    return width


def _fit_menu_line(line: str, width: int = MAX_MENU_WIDTH) -> str:
    """Clip a menu line to width cells and pad it to erase old text."""
    width = max(1, width)
    if _display_width(line) > width:
        clipped = []
        used = 0
        limit = width - 1
        for char in line:
            char_width = _display_width(char)
            if used + char_width > limit:
                break
            clipped.append(char)
            used += char_width
        line = "".join(clipped) + "…"
    return line + (" " * max(0, width - _display_width(line)))


def _menu_render_width() -> int:
    """Use the available terminal width, never exceeding 100 columns."""
    try:
        columns = shutil.get_terminal_size((MAX_MENU_WIDTH, 24)).columns
    except OSError:
        columns = MAX_MENU_WIDTH
    return max(1, min(MAX_MENU_WIDTH, columns or MAX_MENU_WIDTH))


def _save_menu_origin() -> None:
    """Hide the caret and save the menu's top-left cursor position."""
    sys.stdout.write("\x1b[?25l\r\x1b[s")
    sys.stdout.flush()


def _show_menu_cursor() -> None:
    """Restore the terminal caret after interactive menu selection."""
    sys.stdout.write("\x1b[?25h")
    sys.stdout.flush()


def _redraw_menu(
    title: str,
    options: list[str],
    current: int,
    numbered: bool,
    width: int,
) -> None:
    """Redraw the padded menu frame at its saved origin in one write."""
    frame = ["\x1b[u"]
    for line in _menu_lines(title, options, current=current, numbered=numbered):
        frame.extend(("\r", _fit_menu_line(line, width), "\r\n"))
    sys.stdout.write("".join(frame))
    sys.stdout.flush()


def _arrow_keys_available() -> bool:
    try:
        import termios  # noqa: F401
        import tty  # noqa: F401
        return True
    except ImportError:
        return False


def _arrow_selection(
    title: str, options: list[str], initial: int, numbered: bool = True
) -> int:
    import select
    import termios
    import tty

    fd = sys.stdin.fileno()
    try:
        old = termios.tcgetattr(fd)
    except Exception:
        raise TerminalSetupError()
    index = initial
    width = _menu_render_width()

    def redraw() -> None:
        _redraw_menu(title, options, index, numbered, width)

    try:
        try:
            tty.setraw(fd)
        except Exception:
            raise TerminalSetupError()
        _save_menu_origin()
        redraw()
        while True:
            ch = sys.stdin.read(1)
            if ch == "\x1b":
                r, _, _ = select.select([sys.stdin], [], [], 0.1)
                if not r:
                    raise SelectionCancelled()
                seq = sys.stdin.read(1) + sys.stdin.read(1)
                if seq == "[A":
                    index = (index - 1) % len(options)
                elif seq == "[B":
                    index = (index + 1) % len(options)
                else:
                    raise SelectionCancelled()
                redraw()
            elif ch in ("\r", "\n"):
                return index
            elif ch == "\x03":
                raise SelectionCancelled()
    finally:
        try:
            termios.tcsetattr(fd, termios.TCSADRAIN, old)
        finally:
            _show_menu_cursor()


def _enable_windows_vt():
    """Enable VT processing on Windows; return a restore callable."""
    if sys.platform != "win32":
        return None
    import ctypes
    from ctypes import wintypes

    STD_OUTPUT_HANDLE = 0xFFFFFFF5  # DWORD: STD_OUTPUT_HANDLE (-11)
    ENABLE_PROCESSED_OUTPUT = 0x0001
    ENABLE_VIRTUAL_TERMINAL_PROCESSING = 0x0004

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.GetStdHandle.argtypes = [wintypes.DWORD]
    kernel32.GetStdHandle.restype = ctypes.c_void_p
    kernel32.GetConsoleMode.argtypes = [
        ctypes.c_void_p,
        ctypes.POINTER(wintypes.DWORD),
    ]
    kernel32.GetConsoleMode.restype = wintypes.BOOL
    kernel32.SetConsoleMode.argtypes = [ctypes.c_void_p, wintypes.DWORD]
    kernel32.SetConsoleMode.restype = wintypes.BOOL

    handle = kernel32.GetStdHandle(STD_OUTPUT_HANDLE)
    if not handle or handle == ctypes.c_void_p(-1).value:
        return None
    mode = wintypes.DWORD()
    if not kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
        return None
    original_mode = mode.value
    new_mode = (
        original_mode
        | ENABLE_PROCESSED_OUTPUT
        | ENABLE_VIRTUAL_TERMINAL_PROCESSING
    )
    if not kernel32.SetConsoleMode(handle, new_mode):
        return None

    def restore() -> None:
        ok = kernel32.SetConsoleMode(handle, original_mode)
        if not ok:
            raise RuntimeError(
                "Unable to restore the original console mode."
            )

    return restore


def _arrow_selection_windows(
    title: str, options: list[str], initial: int, numbered: bool = True
) -> int:
    import msvcrt

    vt_restore = _enable_windows_vt()
    if vt_restore is None:
        raise TerminalSetupError()
    index = initial
    width = _menu_render_width()

    def redraw() -> None:
        _redraw_menu(title, options, index, numbered, width)

    try:
        _save_menu_origin()
        redraw()
        while True:
            ch = msvcrt.getwch()
            if ch in ("\r", "\n"):
                return index
            if ch in ("\x1b", "\x03"):
                raise SelectionCancelled()
            if ch in ("\x00", "\xe0"):
                code = msvcrt.getwch()
                if code == "H":
                    index = (index - 1) % len(options)
                    redraw()
                elif code == "P":
                    index = (index + 1) % len(options)
                    redraw()
    finally:
        try:
            _show_menu_cursor()
        finally:
            vt_restore()


def _input_selection(
    title: str,
    options: list[str],
    initial: int,
    on_eof: str,
    aliases: list[list[str]] | None = None,
    numbered: bool = True,
) -> int:
    menu_origin_saved = False

    def show_menu() -> None:
        nonlocal menu_origin_saved
        # Keep any stage notice above the menu. On invalid input, redraw only
        # the menu area rather than erasing the notice or fixed app header.
        if sys.stdin.isatty() and sys.stdout.isatty():
            if menu_origin_saved:
                sys.stdout.write("\x1b[u\x1b[J")
            else:
                sys.stdout.write("\x1b[s")
                menu_origin_saved = True
            sys.stdout.flush()
        print(title)
        for i, opt in enumerate(options, start=1):
            if numbered:
                print(f"{i}. {opt}")
            else:
                print(opt)
        if numbered:
            print("Enter the number of the desired option, or the option text.")
        else:
            print("Enter the option text.")

    show_menu()
    while True:
        try:
            raw = input("Select: ").strip()
        except EOFError:
            if on_eof == "default":
                return initial
            raise SelectionCancelled()
        if raw == "":
            if on_eof == "default":
                return initial
            raise SelectionCancelled()
        lowered = raw.lower()
        if lowered.isdigit():
            n = int(lowered)
            if 1 <= n <= len(options):
                return n - 1
        for i, opt in enumerate(options):
            if lowered == opt.lower():
                return i
        if aliases is not None:
            for i, alias_list in enumerate(aliases):
                if lowered in [a.lower() for a in alias_list]:
                    return i
        print("Invalid choice.")
        show_menu()


def choose_from_list(
    title: str,
    options: list[str],
    initial: int = 0,
    on_eof: str = "default",
    aliases: list[list[str]] | None = None,
    numbered: bool = True,
) -> int:
    """Unified menu selection.

    Interactive (TTY + termios/tty on POSIX, msvcrt on Windows):
    arrow keys, Enter to confirm, Esc/Ctrl+C cancels.
    Otherwise falls back to a numbered text menu; on_eof controls
    EOF/empty behavior ("default" -> return initial, "cancel" -> raise).
    """
    if sys.stdin.isatty() and sys.stdout.isatty():
        try:
            if sys.platform == "win32":
                return _arrow_selection_windows(title, options, initial, numbered)
            if _arrow_keys_available():
                return _arrow_selection(title, options, initial, numbered)
        except KeyboardInterrupt:
            raise SelectionCancelled()
        except TerminalSetupError:
            pass
    return _input_selection(title, options, initial, on_eof, aliases, numbered)


# --- backup ---


def create_backup(db_path: Path, progress=None) -> Path:
    """Create a consistent SQLite backup and optionally report page progress."""
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    backup = db_path.with_name(f"{db_path.stem}.backup_{stamp}{db_path.suffix}")
    try:
        with closing(sqlite3.connect(str(db_path), timeout=30)) as source:
            source.execute("PRAGMA busy_timeout = 30000")
            with closing(sqlite3.connect(str(backup))) as dest:
                def report(status, remaining, total):
                    if progress:
                        progress(total - remaining, total)
                source.backup(dest, pages=256, progress=report, sleep=0.05)
        return backup
    except Exception:
        try:
            backup.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def confirm_remove_backup(backup: Path) -> str:
    """Return one of "delete", "always", "keep", "never", or "cancel"."""
    lang = _ACTIVE_LANGUAGE
    labels = LANGUAGE_BACKUP_OPTIONS.get(
        lang, LANGUAGE_BACKUP_OPTIONS[TRANSLATION_FALLBACK]
    )
    options = list(labels)
    numbered = not (sys.stdin.isatty() and _arrow_keys_available())
    try:
        index = choose_from_list(
            translate("delete_backup_prompt"),
            options,
            initial=2,
            on_eof="cancel",
            aliases=[[label] for label in labels],
            numbered=numbered,
        )
    except SelectionCancelled:
        return "cancel"
    return ["delete", "always", "keep", "never"][index]


def remove_backup(backup: Path) -> None:
    try:
        import send2trash

        send2trash.send2trash(str(backup))
    except ImportError:
        try:
            backup.unlink(missing_ok=True)
        except OSError:
            pass
    except Exception:
        try:
            backup.unlink(missing_ok=True)
        except OSError:
            pass


# Selected language for the current run (avoids rereading the config on
# every message).
_ACTIVE_LANGUAGE = TRANSLATION_FALLBACK


def language_options() -> list[str]:
    """Return native names only; codes are accepted as text-input aliases."""
    options = []
    for i, (_, name) in enumerate(LANGUAGE_CHOICES):
        options.append(f"{name} (default)" if i == 0 else name)
    return options


def select_language() -> str:
    global _ACTIVE_LANGUAGE
    config = load_config()
    lang = config.get("language")
    if isinstance(lang, str):
        canonical_lang = LEGACY_LANGUAGE_CODES.get(lang, lang)
        if canonical_lang in TRANSLATIONS:
            _ACTIVE_LANGUAGE = canonical_lang
            if canonical_lang != lang:
                config["language"] = canonical_lang
                save_config(config)
            return canonical_lang

    options = language_options()
    aliases = [[code, name] for code, name in LANGUAGE_CHOICES]
    for legacy_code, current_code in LEGACY_LANGUAGE_CODES.items():
        for aliases_for_language in aliases:
            if current_code in aliases_for_language:
                aliases_for_language.append(legacy_code)
                break
    index = choose_from_list(
        "Choose language (press Enter for English):",
        options,
        initial=0,
        on_eof="default",
        aliases=aliases,
        numbered=False,
    )
    lang = LANGUAGE_CHOICES[index][0]
    _ACTIVE_LANGUAGE = lang
    config["language"] = lang
    if not save_config(config):
        print(translate("language_not_saved"))
    return lang


def translate(key: str) -> str:
    messages = TRANSLATIONS.get(_ACTIVE_LANGUAGE)
    if messages and key in messages:
        return messages[key]
    return TRANSLATIONS[TRANSLATION_FALLBACK][key]


def application_version() -> str:
    return APP_VERSION

def build_date() -> str:
    try:
        target = Path(sys.executable if getattr(sys, "frozen", False) else __file__)
        built = datetime.fromtimestamp(target.stat().st_mtime)
        return f"{built.day} {built.strftime('%b %Y')}"
    except OSError:
        built = datetime.now()
        return f"{built.day} {built.strftime('%b %Y')}"


class ApplicationScreen:
    """Persistent application header with a replaceable stage area."""
    def __init__(self):
        self.interactive = bool(sys.stdin.isatty() and sys.stdout.isatty())
        self.show_header()

    def show_header(self):
        sys.stdout.write(
            f"qbdbcleaner v{application_version()} ({build_date()})\n"
            "qBittorrent fastresume database cleaner\n"
            "---------------------------------------\n"
        )
        sys.stdout.flush()

    def show(self, *lines):
        if self.interactive:
            sys.stdout.write("\x1b[?25l\x1b[4;1H\x1b[J")
        else:
            sys.stdout.write("\n")
        for line in lines:
            sys.stdout.write(str(line) + "\n")
        sys.stdout.flush()

    def finish(self, *lines):
        self.show(*lines, "", "Press any key to exit...")
        try:
            wait_for_key()
        except (EOFError, OSError, ValueError):
            pass
        finally:
            if self.interactive:
                sys.stdout.write("\x1b[?25h")
                sys.stdout.flush()


def format_bytes(value: int) -> str:
    amount = float(max(0, value))
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if amount < 1024 or unit == "TB":
            return f"{amount:.2f} {unit}"
        amount /= 1024
    return f"{amount:.2f} TB"


def _run_application() -> int:
    screen = ApplicationScreen()
    try:
        # Language selection is the first screen; its menu already has a title.
        select_language()

        # 0b. Visible database discovery stage.
        screen.show(translate("stage_search"))
        databases = find_databases()
        if not databases:
            screen.finish(translate("database_not_found"))
            return 1

        # 1. Explicit choice is mandatory even for one discovered database.
        selection_notice = None
        while True:
            menu_title_lines = [translate("stage_found").format(count=len(databases))]
            if selection_notice:
                menu_title_lines.extend(selection_notice)
            menu_title_lines.extend(["", translate("stage_choose")])
            # Clear the previous stage; the count, any warning, and the menu
            # title are rendered together so text fallback cannot erase context.
            screen.show()
            try:
                selected = choose_from_list(
                    "\\n".join(menu_title_lines),
                    [str(path) for path in databases],
                    initial=0,
                    on_eof="cancel",
                    numbered=True,
                )
            except SelectionCancelled:
                screen.finish(translate("stage_cancelled"))
                return 0
            db_path = databases[selected]

            # 1a. Check qBittorrent only for the live profile database.
            # An application-folder copy is independent and may be cleaned
            # while qBittorrent itself is running.
            if is_qbittorrent_profile_database(db_path):
                try:
                    running = qbittorrent_is_running()
                except RuntimeError:
                    selection_notice = [translate("qbittorrent_check_failed")]
                    continue
                if running:
                    selection_notice = [
                        translate("stage_qb_running"),
                        translate("stage_qb_close"),
                    ]
                    continue
            break

        # Stage 2. Verify disk space repeatedly until it is safe to proceed.
        # Include the WAL file in the footprint, then reserve space for both
        # the backup copy and SQLite's temporary VACUUM output, plus a margin.
        while True:
            screen.show(translate("stage_check_space"))
            database_footprint = db_path.stat().st_size
            wal_path = Path(str(db_path) + "-wal")
            try:
                if wal_path.is_file():
                    database_footprint += wal_path.stat().st_size
            except OSError:
                pass
            free_space = shutil.disk_usage(db_path.parent).free
            safety_margin = max(64 * 1024 * 1024, database_footprint // 10)
            required_space = (database_footprint * 2) + safety_margin
            if free_space >= required_space:
                break

            screen.show(
                translate("stage_no_space"),
                translate("stage_space_values").format(
                    database=format_bytes(database_footprint),
                    available=format_bytes(free_space),
                ),
                translate("stage_space_required").format(
                    required=format_bytes(required_space)
                ),
                translate("stage_space_retry"),
            )
            if not wait_for_enter_or_escape(translate("stage_space_input")):
                screen.finish(translate("stage_space_cancelled"))
                return 0

        # Keep the main database's actual pre-cleaning size for the final report.
        original_size = db_path.stat().st_size

        # 2. Backup begins only after the explicit database selection.
        screen.show(translate("stage_backup"), str(db_path))
        last_backup_update = 0.0
        last_backup_percent = -1
        def backup_progress(done, total):
            nonlocal last_backup_update, last_backup_percent
            if not screen.interactive:
                return
            now = time.monotonic()
            percent = int(100 * done / total) if total else 100
            if percent < 100 and now - last_backup_update < 0.5:
                return
            if percent == last_backup_percent and percent < 100:
                return
            last_backup_update = now
            last_backup_percent = percent
            pct = 100.0 * done / total if total else 100.0
            screen.show(
                translate("stage_backup"),
                translate("stage_backup_progress").format(
                    done=done, total=total, percent=pct
                ),
            )
        backup = create_backup(db_path, progress=backup_progress)
        screen.show(
            translate("stage_backup_done"),
            str(backup),
            f"Размер: {format_bytes(backup.stat().st_size)}",
        )

        # 3. VACUUM exposes activity, but SQLite has no reliable percent API.
        screen.show(translate("stage_cleaning"))
        last_clean_update = 0.0
        def clean_progress(_state, _unused):
            nonlocal last_clean_update
            if not screen.interactive:
                return
            now = time.monotonic()
            if now - last_clean_update < 0.75:
                return
            last_clean_update = now
            screen.show(translate("stage_cleaning"), translate("stage_cleaning_activity"))
        try:
            clean_database(db_path, progress=clean_progress)
            new_size = db_path.stat().st_size
        except Exception as exc:
            screen.finish(
                "Очистка не удалась. Резервная копия сохранена.",
                f"Бэкап: {backup}",
                str(exc),
            )
            return 1

        # 4. Show actual before/after file sizes.
        freed = max(0, original_size - new_size)
        screen.show(
            translate("stage_cleaned"),
            "",
            translate("stage_before").format(size=format_bytes(original_size)),
            translate("stage_after").format(size=format_bytes(new_size)),
            translate("stage_freed").format(size=format_bytes(freed)),
            "",
            translate("stage_backup_location").format(path=backup),
            "",
            translate("stage_continue"),
        )
        # Keep the measured result visible until the user has read it.
        if not wait_for_enter_or_escape(translate("stage_continue_input")):
            screen.finish(
                translate("stage_backup_kept").format(path=backup),
                "",
                translate("stage_finished"),
            )
            return 0

        # Ask about backup; only always/never are persisted.
        config = load_config()
        policy = config.get("backup_policy")
        if policy in ("always", "never"):
            action = policy
        else:
            action = confirm_remove_backup(backup)

        if action in ("always", "never"):
            config["backup_policy"] = action
            save_config(config)
        if action in ("always", "delete"):
            remove_backup(backup)
            backup_message = translate("stage_backup_deleted")
        else:
            backup_message = translate("stage_backup_kept").format(path=backup)

        # 6. Final screen waits for an explicit key press.
        screen.finish(backup_message, "", translate("stage_finished"))
        return 0
    except SelectionCancelled:
        screen.finish("Работа отменена пользователем.")
        return 0
    except Exception as exc:
        screen.finish(translate("stage_error"), str(exc))
        return 1


def main() -> int:
    try:
        acquire_instance_lock()
    except InstanceAlreadyRunning as exc:
        pid = str(exc.pid) if exc.pid is not None else "unknown"
        print(translate("instance_already_running").format(pid=pid))
        return 1
    except OSError:
        print(translate("instance_lock_failed"))
        return 1

    try:
        return _run_application()
    finally:
        release_instance_lock()


if __name__ == "__main__":
    raise SystemExit(main())
