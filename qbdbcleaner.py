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
    ("zh-CN", "中文 (简体)"),
    ("zh-TW", "中文 (繁體)"),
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
    "de": {
        "run_only_while_qbittorrent_closed":
            "Führen Sie das Programm nur aus, wenn qBittorrent vollständig geschlossen ist.",
        "database_not_found": "Datenbank nicht gefunden.",
        "qbittorrent_running":
            "qBittorrent läuft. Schließen Sie es und versuchen Sie es erneut.",
        "backup_created": "Backup erstellt: {path}",
        "clean_complete": "Aufräumen abgeschlossen.",
        "delete_backup_prompt":
            "Backup löschen? (y)es / (n)o / (a)lways / (x)never",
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
            "Supprimer la sauvegarde ? (y)es / (n)o / (a)lways / (x)never",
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
            "¿Eliminar la copia de seguridad? (y)es / (n)o / (a)lways / (x)never",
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
            "Eliminare il backup? (y)es / (n)o / (a)lways / (x)never",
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
            "Excluir o backup? (y)es / (n)o / (a)lways / (x)never",
    },
    "zh-CN": {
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
    "zh-TW": {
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
            "백업을 삭제하시겠습니까? (y)es / (n)o / (a)lways / (x)never",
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
            "هل تريد حذف النسخة الاحتياطية؟ (y)es / (n)o / (a)lways / (x)never",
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
            "बैकअप हटाएँ? (y)es / (n)o / (a)lways / (x)never",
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
            "Backup verwijderen? (y)es / (n)o / (a)lways / (x)never",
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
            "Usuń backup? (y)es / (n)o / (a)lways / (x)never",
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
            "Yedek silinir mi? (y)es / (n)o / (a)lways / (x)never",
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
            "Ta bort backupen? (y)es / (n)o / (a)lways / (x)never",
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
            "Видалити резервну копію? (y)es / (n)o / (a)lways / (x)never",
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
            "Opravdu smazat zálohu? (y)es / (n)o / (a)lways / (x)never",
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
            "Θα διαγράψω το backup; (y)es / (n)o / (a)lways / (x)never",
    },
}

TRANSLATION_FALLBACK = "en"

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
    "zh-CN": ["是", "是，总是", "否", "否，从不"],
    "zh-TW": ["是", "是，永遠", "否", "否，從不"],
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
    # When compiled with Nuitka, use the folder containing the EXE.
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def find_database() -> Path | None:
    folder = app_folder()
    candidate = folder / DB_NAME
    if candidate.is_file():
        return candidate
    return None


def qbittorrent_is_running() -> bool:
    # Prefer psutil; fall back to scanning /proc (Linux).
    try:
        import psutil

        for proc in psutil.process_iter(["name"]):
            try:
                name = proc.info["name"] or ""
            except Exception:
                continue
            if "qbittorrent" in name.lower():
                return True
    except ImportError:
        pass
    import os

    for pid in os.listdir("/proc"):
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


def clean_database(db_path: Path) -> tuple[int, int, Path | None]:
    original_size = db_path.stat().st_size
    backup_path: Path | None = None

    with closing(sqlite3.connect(str(db_path), timeout=30)) as connection:
        connection.execute("PRAGMA busy_timeout = 30000")
        integrity_check(connection)

        free_pages_before = int(
            connection.execute("PRAGMA freelist_count").fetchone()[0]
        )

        if free_pages_before == 0:
            return 0, 0, None

        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        backup_path = db_path.with_name(
            f"{db_path.stem}.backup_{stamp}{db_path.suffix}"
        )

        # SQLite's backup API produces a consistent backup, including any
        # committed data that may currently reside in a WAL file.
        with closing(sqlite3.connect(str(backup_path))) as backup:
            connection.backup(backup)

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
    _ = reclaimed_pages, reduced_bytes
    return reclaimed_pages, reduced_bytes, backup_path


def wait_for_key() -> None:
    # Wait for a single key press (raw mode).
    import termios
    import tty

    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    try:
        tty.setraw(fd)
        sys.stdin.read(1)
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)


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


def _choose_index_arrow(options: list[str]) -> int:
    import termios
    import tty

    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    index = 0
    try:
        tty.setraw(fd)
        while True:
            ch = sys.stdin.read(1)
            if ch == "\x1b":
                seq = sys.stdin.read(1) + sys.stdin.read(1)
                if seq == "[A":
                    index = (index - 1) % len(options)
                elif seq == "[B":
                    index = (index + 1) % len(options)
            elif ch in ("\r", "\n"):
                return index
            elif ch == "\x03":
                raise KeyboardInterrupt
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)


def _choose_index_from_input(options: list[str], prompt: str) -> int:
    while True:
        try:
            raw = input(prompt).strip()
        except EOFError:
            return 0
        if raw == "":
            return 0
        lowered = raw.lower()
        for i, opt in enumerate(options):
            if lowered == opt.lower():
                return i
        if lowered.isdigit():
            n = int(lowered)
            if 1 <= n <= len(options):
                return n - 1
        for i, opt in enumerate(options):
            name = opt.split(". ", 1)[-1] if ". " in opt else opt
            if lowered == name.lower():
                return i
        for i, opt in enumerate(options):
            if "(" in opt and ")" in opt:
                token = opt.split("(")[1].split(")")[0]
                if lowered == token.lower():
                    return i
        print("Invalid choice.")


def _arrow_keys_available() -> bool:
    try:
        import termios  # noqa: F401
        import tty  # noqa: F401
        return True
    except ImportError:
        return False


def _choose_from_list(options: list[str], prompt: str) -> int:
    if sys.stdin.isatty() and _arrow_keys_available():
        return _choose_index_arrow(options)
    return _choose_index_from_input(options, prompt)


def select_language() -> str:
    config = load_config()
    lang = config.get("language")
    if lang in TRANSLATIONS:
        return lang

    print("Choose language:")
    for i, (code, name) in enumerate(LANGUAGE_CHOICES, start=1):
        print(f"{i}. {name}")

    if sys.stdin.isatty() and _arrow_keys_available():
        options = [f"{i}. {name}" for i, (code, name) in enumerate(LANGUAGE_CHOICES, start=1)]
        index = _choose_index_arrow(options)
    else:
        # Non-interactive fallback: accept a 2-letter code (case-insensitive),
        # a native name, a number, or empty input (defaults to English).
        while True:
            try:
                raw = input("Language: ").strip()
            except EOFError:
                raw = ""
            if raw == "":
                index = 0
                break
            lowered = raw.lower()
            matched = False
            for i, (code, name) in enumerate(LANGUAGE_CHOICES):
                if lowered == code or lowered == name.lower():
                    index = i
                    matched = True
                    break
            if matched:
                break
            if lowered.isdigit():
                n = int(lowered)
                if 1 <= n <= len(LANGUAGE_CHOICES):
                    index = n - 1
                    break
            print("Invalid choice.")
            continue

    lang = LANGUAGE_CHOICES[index][0]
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
    lang = load_config().get("language", TRANSLATION_FALLBACK)
    labels = LANGUAGE_BACKUP_OPTIONS.get(lang, LANGUAGE_BACKUP_OPTIONS[TRANSLATION_FALLBACK])
    options = [f"{i}. {label}" for i, label in enumerate(labels, start=1)]
    if sys.stdin.isatty() and _arrow_keys_available():
        index = _choose_from_list(options, prompt="Delete backup? ")
    else:
        index = _choose_index_from_input(options, prompt="Delete backup? ")
    return index in (0, 1)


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
