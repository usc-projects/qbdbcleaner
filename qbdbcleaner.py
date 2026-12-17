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
APP_VERSION = "0.6.5.21"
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

TRANSLATION_FALLBACK = "en"

# All user-facing text for each supported locale lives in one dictionary.
# Keep keys explicit: this avoids positional translation arrays and stale
# partial locale dictionaries.
BACKUP_OPTION_KEYS = (
    "backup_option_delete",
    "backup_option_delete_always",
    "backup_option_keep",
    "backup_option_keep_never",
)

TRANSLATIONS = {
    "en": {
        "language_selection_prompt": "Choose preferred language:",
        "backup_option_delete": "Yes",
        "backup_option_delete_always": "Yes, always",
        "backup_option_keep": "No",
        "backup_option_keep_never": "No, never",
        "database_not_found": "Database not found.",
        "qbittorrent_check_failed": "Unable to determine whether qBittorrent is running.",
        "language_not_saved": "Could not save the language setting.",
        "instance_already_running": "Another instance is already running (PID: {pid}).",
        "instance_lock_failed": "Unable to create or acquire the application lock.",
        "delete_backup_prompt": "Delete backup? (Move to Recycle Bin if possible)",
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
        "stage_backup": "Creating database backup...",
        "stage_backup_progress": "Pages copied: {done}/{total} ({percent:.1f}%)",
        "stage_backup_done": "Backup created:",
        "stage_backup_location": "Backup file: {path}",
        "stage_backup_size": "Size: {size}",
        "stage_cleaning": "Cleaning the database. Please wait.",
        "stage_cleaning_activity": "SQLite VACUUM is running...",
        "stage_cleaned": "Database cleaned successfully.",
        "stage_before": "Before: {size}",
        "stage_after": "After: {size}",
        "stage_freed": "Space reclaimed: {size}",
        "stage_backup_failed": "Cleaning failed; the backup was kept.",
        "stage_backup_deleted": "Backup deleted.",
        "stage_backup_kept": "Backup kept: {path}",
        "stage_cancelled": "Operation cancelled.",
        "stage_finished": "Work completed.",
        "stage_error": "An error occurred:",
        "stage_continue": "Press Enter to continue to backup options, or Esc to exit and keep the backup.",
        "stage_continue_input": "Press Enter to continue, or Esc to exit and keep the backup: ",
        "stage_press_any_key": "Press any key to exit...",
        "stage_select": "Select: ",
        "stage_invalid_choice": "Invalid choice.",
        "stage_input_hint": "Enter a number or option name.",
        "app_subtitle": "qBittorrent fastresume database cleaner",
        "stage_application_folder": "Application folder",
        "stage_profile": "qBittorrent profile",
    },
    "ru": {
        "language_selection_prompt": "Выберите предпочитаемый язык:",
        "backup_option_delete": "Да",
        "backup_option_delete_always": "Да, всегда",
        "backup_option_keep": "Нет",
        "backup_option_keep_never": "Нет, всегда",
        "database_not_found": "База данных не найдена.",
        "qbittorrent_check_failed": "Не удалось определить, запущен ли qBittorrent.",
        "language_not_saved": "Не удалось сохранить настройку языка.",
        "instance_already_running": "Программа уже запущена (PID: {pid}).",
        "instance_lock_failed": "Не удалось создать или получить блокировку программы.",
        "delete_backup_prompt": "Удалить резервную копию? (По возможности переместить в корзину)",
        "stage_search": "Ищем базы данных qBittorrent... Пожалуйста, подождите.",
        "stage_found": "Найдено баз данных: {count}",
        "stage_choose": "Выберите базу данных для очистки:",
        "stage_hint": "Стрелки — выбор, Enter — подтвердить, Esc — выход.",
        "stage_qb_running": "qBittorrent запущен. Активную базу данных нельзя изменять.",
        "stage_qb_close": "Закройте qBittorrent, затем выберите базу данных снова.",
        "stage_check_space": "Проверяем свободное место на диске...",
        "stage_no_space": "Недостаточно свободного места для резервной копии и сжатия базы данных.",
        "stage_space_values": "Размер базы вместе с WAL: {database}; свободно: {available}.",
        "stage_space_required": "Требуется свободного места (резервная копия + сжатие + запас): {required}.",
        "stage_space_retry": "Освободите место и нажмите Enter для повторной проверки. Esc — выход.",
        "stage_space_input": "Enter — повторить проверку; введите esc для выхода: ",
        "stage_space_cancelled": "Операция отменена. Резервная копия не создавалась.",
        "stage_backup": "Создаём резервную копию базы данных...",
        "stage_backup_progress": "Скопировано страниц: {done}/{total} ({percent:.1f}%)",
        "stage_backup_done": "Резервная копия создана:",
        "stage_backup_location": "Файл резервной копии: {path}",
        "stage_backup_size": "Размер: {size}",
        "stage_cleaning": "Очищаем базу данных. Пожалуйста, подождите.",
        "stage_cleaning_activity": "Выполняется SQLite VACUUM...",
        "stage_cleaned": "База данных успешно очищена.",
        "stage_before": "До: {size}",
        "stage_after": "После: {size}",
        "stage_freed": "Освобождено места: {size}",
        "stage_backup_failed": "Очистка не удалась. Резервная копия сохранена.",
        "stage_backup_deleted": "Резервная копия удалена.",
        "stage_backup_kept": "Резервная копия сохранена: {path}",
        "stage_cancelled": "Работа отменена.",
        "stage_finished": "Работа завершена.",
        "stage_error": "Произошла ошибка:",
        "stage_continue": "Нажмите Enter, чтобы перейти к параметрам резервной копии, или Esc, чтобы выйти и сохранить её.",
        "stage_continue_input": "Enter — продолжить; Esc — выйти и сохранить резервную копию: ",
        "stage_press_any_key": "Нажмите любую клавишу для выхода...",
        "stage_select": "Выберите: ",
        "stage_invalid_choice": "Неверный выбор.",
        "stage_input_hint": "Введите номер варианта или его название.",
        "app_subtitle": "Очистка базы fastresume qBittorrent",
        "stage_application_folder": "Папка программы",
        "stage_profile": "Профиль qBittorrent",
    },
    "de": {
        "language_selection_prompt": "Bevorzugte Sprache auswählen:",
        "backup_option_delete": "Ja",
        "backup_option_delete_always": "Ja, immer",
        "backup_option_keep": "Nein",
        "backup_option_keep_never": "Nein, nie",
        "database_not_found": "Datenbank nicht gefunden.",
        "qbittorrent_check_failed": "Der Status von qBittorrent kann nicht ermittelt werden.",
        "language_not_saved": "Die Spracheinstellung konnte nicht gespeichert werden.",
        "instance_already_running": "Eine weitere Instanz läuft bereits (PID: {pid}).",
        "instance_lock_failed": "Die Anwendungssperre kann nicht erstellt oder übernommen werden.",
        "delete_backup_prompt": "Sicherung löschen? (Wenn möglich in den Papierkorb verschieben)",
        "stage_search": "Suche nach qBittorrent-Datenbanken... Bitte warten.",
        "stage_found": "Gefundene Datenbanken: {count}",
        "stage_choose": "Zu bereinigende Datenbank auswählen:",
        "stage_hint": "Mit den Pfeiltasten navigieren, Enter bestätigen, Esc beenden.",
        "stage_qb_running": "qBittorrent läuft. Die aktive Datenbank kann nicht geändert werden.",
        "stage_qb_close": "qBittorrent schließen und die Datenbank erneut auswählen.",
        "stage_check_space": "Der verfügbare Speicherplatz wird geprüft...",
        "stage_no_space": "Nicht genügend Speicherplatz für Sicherung und Datenbankkomprimierung.",
        "stage_space_values": "Datenbankgröße einschließlich WAL: {database}; verfügbar: {available}.",
        "stage_space_required": "Benötigter freier Speicherplatz (Sicherung + Komprimierung + Reserve): {required}.",
        "stage_space_retry": "Speicherplatz freigeben und Enter zur erneuten Prüfung drücken. Esc zum Beenden.",
        "stage_space_input": "Enter zur erneuten Prüfung drücken oder esc zum Beenden eingeben: ",
        "stage_space_cancelled": "Vorgang abgebrochen. Es wurde keine Sicherung erstellt.",
        "stage_backup": "Datenbanksicherung wird erstellt...",
        "stage_backup_progress": "Kopierte Seiten: {done}/{total} ({percent:.1f}%)",
        "stage_backup_done": "Sicherung erstellt:",
        "stage_backup_location": "Sicherungsdatei: {path}",
        "stage_backup_size": "Größe: {size}",
        "stage_cleaning": "Datenbank wird bereinigt. Bitte warten.",
        "stage_cleaning_activity": "SQLite VACUUM wird ausgeführt...",
        "stage_cleaned": "Datenbank erfolgreich bereinigt.",
        "stage_before": "Vorher: {size}",
        "stage_after": "Nachher: {size}",
        "stage_freed": "Freigegebener Speicherplatz: {size}",
        "stage_backup_failed": "Bereinigung fehlgeschlagen; die Sicherung wurde beibehalten.",
        "stage_backup_deleted": "Sicherung gelöscht.",
        "stage_backup_kept": "Sicherung beibehalten: {path}",
        "stage_cancelled": "Vorgang abgebrochen.",
        "stage_finished": "Vorgang abgeschlossen.",
        "stage_error": "Ein Fehler ist aufgetreten:",
        "stage_continue": "Enter drücken, um zu den Sicherungsoptionen zu wechseln, oder Esc zum Beenden und Beibehalten der Sicherung.",
        "stage_continue_input": "Enter zum Fortfahren drücken oder Esc zum Beenden und Beibehalten der Sicherung: ",
        "stage_press_any_key": "Zum Beenden eine beliebige Taste drücken...",
        "stage_select": "Auswahl: ",
        "stage_invalid_choice": "Ungültige Auswahl.",
        "stage_input_hint": "Geben Sie die Nummer oder den Namen einer Option ein.",
        "app_subtitle": "Bereinigung der qBittorrent-Fastresume-Datenbank",
        "stage_application_folder": "Anwendungsordner",
        "stage_profile": "qBittorrent-Profil",
    },
    "fr": {
        "language_selection_prompt": "Choisissez votre langue préférée :",
        "backup_option_delete": "Oui",
        "backup_option_delete_always": "Oui, toujours",
        "backup_option_keep": "Non",
        "backup_option_keep_never": "Non, jamais",
        "database_not_found": "Base de données introuvable.",
        "qbittorrent_check_failed": "Impossible de déterminer si qBittorrent est en cours d’exécution.",
        "language_not_saved": "Impossible d’enregistrer le choix de langue.",
        "instance_already_running": "Une autre instance est déjà en cours d’exécution (PID : {pid}).",
        "instance_lock_failed": "Impossible de créer ou d’obtenir le verrou de l’application.",
        "delete_backup_prompt": "Supprimer la sauvegarde ? (La déplacer vers la corbeille si possible)",
        "stage_search": "Recherche des bases de données qBittorrent... Veuillez patienter.",
        "stage_found": "Bases de données trouvées : {count}",
        "stage_choose": "Choisissez la base de données à nettoyer :",
        "stage_hint": "Utilisez les flèches, Entrée pour confirmer, Échap pour quitter.",
        "stage_qb_running": "qBittorrent est en cours d’exécution. La base active ne peut pas être modifiée.",
        "stage_qb_close": "Fermez qBittorrent, puis choisissez à nouveau la base de données.",
        "stage_check_space": "Vérification de l’espace disque disponible...",
        "stage_no_space": "Espace disque insuffisant pour la sauvegarde et la compaction de la base.",
        "stage_space_values": "Taille de la base avec WAL : {database} ; espace disponible : {available}.",
        "stage_space_required": "Espace libre requis (sauvegarde + compaction + marge de sécurité) : {required}.",
        "stage_space_retry": "Libérez de l’espace, puis appuyez sur Entrée pour vérifier à nouveau. Échap pour quitter.",
        "stage_space_input": "Appuyez sur Entrée pour vérifier à nouveau ou saisissez esc pour quitter : ",
        "stage_space_cancelled": "Opération annulée. Aucune sauvegarde n’a été créée.",
        "stage_backup": "Création de la sauvegarde de la base de données...",
        "stage_backup_progress": "Pages copiées : {done}/{total} ({percent:.1f} %)",
        "stage_backup_done": "Sauvegarde créée :",
        "stage_backup_location": "Fichier de sauvegarde : {path}",
        "stage_backup_size": "Taille : {size}",
        "stage_cleaning": "Nettoyage de la base de données. Veuillez patienter.",
        "stage_cleaning_activity": "SQLite VACUUM est en cours...",
        "stage_cleaned": "Base de données nettoyée avec succès.",
        "stage_before": "Avant : {size}",
        "stage_after": "Après : {size}",
        "stage_freed": "Espace récupéré : {size}",
        "stage_backup_failed": "Échec du nettoyage ; la sauvegarde a été conservée.",
        "stage_backup_deleted": "Sauvegarde supprimée.",
        "stage_backup_kept": "Sauvegarde conservée : {path}",
        "stage_cancelled": "Opération annulée.",
        "stage_finished": "Opération terminée.",
        "stage_error": "Une erreur s’est produite :",
        "stage_continue": "Appuyez sur Entrée pour afficher les options de sauvegarde, ou sur Échap pour quitter et conserver la sauvegarde.",
        "stage_continue_input": "Entrée pour continuer, ou Échap pour quitter et conserver la sauvegarde : ",
        "stage_press_any_key": "Appuyez sur une touche pour quitter...",
        "stage_select": "Choix : ",
        "stage_invalid_choice": "Choix invalide.",
        "stage_input_hint": "Saisissez le numéro ou le nom d’une option.",
        "app_subtitle": "Nettoyeur de base Fastresume de qBittorrent",
        "stage_application_folder": "Dossier de l’application",
        "stage_profile": "Profil qBittorrent",
    },
    "es": {
        "language_selection_prompt": "Seleccione su idioma preferido:",
        "backup_option_delete": "Sí",
        "backup_option_delete_always": "Sí, siempre",
        "backup_option_keep": "No",
        "backup_option_keep_never": "No, nunca",
        "database_not_found": "No se encontró la base de datos.",
        "qbittorrent_check_failed": "No se puede determinar si qBittorrent está en ejecución.",
        "language_not_saved": "No se pudo guardar el idioma.",
        "instance_already_running": "Ya hay otra instancia en ejecución (PID: {pid}).",
        "instance_lock_failed": "No se pudo crear ni obtener el bloqueo de la aplicación.",
        "delete_backup_prompt": "¿Eliminar la copia de seguridad? (Mover a la papelera si es posible)",
        "stage_search": "Buscando bases de datos de qBittorrent... Espere.",
        "stage_found": "Bases de datos encontradas: {count}",
        "stage_choose": "Seleccione la base de datos que desea limpiar:",
        "stage_hint": "Use las flechas; Enter para confirmar y Esc para salir.",
        "stage_qb_running": "qBittorrent está en ejecución. No se puede modificar la base de datos activa.",
        "stage_qb_close": "Cierre qBittorrent y vuelva a seleccionar la base de datos.",
        "stage_check_space": "Comprobando el espacio disponible en disco...",
        "stage_no_space": "No hay espacio suficiente para la copia de seguridad y la compactación.",
        "stage_space_values": "Tamaño de la base de datos con WAL: {database}; disponible: {available}.",
        "stage_space_required": "Espacio libre necesario (copia + compactación + margen de seguridad): {required}.",
        "stage_space_retry": "Libere espacio y pulse Enter para comprobar de nuevo. Esc para salir.",
        "stage_space_input": "Pulse Enter para volver a comprobar o escriba esc para salir: ",
        "stage_space_cancelled": "Operación cancelada. No se creó ninguna copia de seguridad.",
        "stage_backup": "Creando copia de seguridad de la base de datos...",
        "stage_backup_progress": "Páginas copiadas: {done}/{total} ({percent:.1f} %)",
        "stage_backup_done": "Copia de seguridad creada:",
        "stage_backup_location": "Archivo de copia de seguridad: {path}",
        "stage_backup_size": "Tamaño: {size}",
        "stage_cleaning": "Limpiando la base de datos. Espere.",
        "stage_cleaning_activity": "SQLite VACUUM está en ejecución...",
        "stage_cleaned": "La base de datos se limpió correctamente.",
        "stage_before": "Antes: {size}",
        "stage_after": "Después: {size}",
        "stage_freed": "Espacio recuperado: {size}",
        "stage_backup_failed": "No se pudo limpiar; se conservó la copia de seguridad.",
        "stage_backup_deleted": "Copia de seguridad eliminada.",
        "stage_backup_kept": "Copia de seguridad conservada: {path}",
        "stage_cancelled": "Operación cancelada.",
        "stage_finished": "Trabajo completado.",
        "stage_error": "Se produjo un error:",
        "stage_continue": "Pulse Enter para ver las opciones de copia de seguridad o Esc para salir y conservarla.",
        "stage_continue_input": "Enter para continuar o Esc para salir y conservar la copia de seguridad: ",
        "stage_press_any_key": "Pulse cualquier tecla para salir...",
        "stage_select": "Seleccionar: ",
        "stage_invalid_choice": "Opción no válida.",
        "stage_input_hint": "Escriba el número o el nombre de una opción.",
        "app_subtitle": "Limpiador de la base fastresume de qBittorrent",
        "stage_application_folder": "Carpeta de la aplicación",
        "stage_profile": "Perfil de qBittorrent",
    },
    "it": {
        "language_selection_prompt": "Seleziona la lingua preferita:",
        "backup_option_delete": "Sì",
        "backup_option_delete_always": "Sì, sempre",
        "backup_option_keep": "No",
        "backup_option_keep_never": "No, mai",
        "database_not_found": "Database non trovato.",
        "qbittorrent_check_failed": "Impossibile determinare se qBittorrent è in esecuzione.",
        "language_not_saved": "Impossibile salvare la lingua selezionata.",
        "instance_already_running": "Un'altra istanza è già in esecuzione (PID: {pid}).",
        "instance_lock_failed": "Impossibile creare o acquisire il blocco dell'applicazione.",
        "delete_backup_prompt": "Eliminare il backup? (Spostarlo nel Cestino, se possibile)",
        "stage_search": "Ricerca dei database di qBittorrent... Attendere.",
        "stage_found": "Database trovati: {count}",
        "stage_choose": "Selezionare il database da pulire:",
        "stage_hint": "Usare le frecce, Invio per confermare, Esc per uscire.",
        "stage_qb_running": "qBittorrent è in esecuzione. Il database attivo non può essere modificato.",
        "stage_qb_close": "Chiudere qBittorrent, quindi selezionare di nuovo il database.",
        "stage_check_space": "Controllo dello spazio libero su disco...",
        "stage_no_space": "Spazio libero insufficiente per il backup e la compattazione del database.",
        "stage_space_values": "Dimensione del database con WAL: {database}; disponibile: {available}.",
        "stage_space_required": "Spazio libero richiesto (backup + compattazione + margine di sicurezza): {required}.",
        "stage_space_retry": "Liberare spazio e premere Invio per ricontrollare. Esc per uscire.",
        "stage_space_input": "Premere Invio per ricontrollare oppure digitare esc per uscire: ",
        "stage_space_cancelled": "Operazione annullata. Nessun backup è stato creato.",
        "stage_backup": "Creazione del backup del database...",
        "stage_backup_progress": "Pagine copiate: {done}/{total} ({percent:.1f}%)",
        "stage_backup_done": "Backup creato:",
        "stage_backup_location": "File di backup: {path}",
        "stage_backup_size": "Dimensione: {size}",
        "stage_cleaning": "Pulizia del database in corso. Attendere.",
        "stage_cleaning_activity": "SQLite VACUUM è in esecuzione...",
        "stage_cleaned": "Database pulito correttamente.",
        "stage_before": "Prima: {size}",
        "stage_after": "Dopo: {size}",
        "stage_freed": "Spazio recuperato: {size}",
        "stage_backup_failed": "Pulizia non riuscita; il backup è stato conservato.",
        "stage_backup_deleted": "Backup eliminato.",
        "stage_backup_kept": "Backup conservato: {path}",
        "stage_cancelled": "Operazione annullata.",
        "stage_finished": "Operazione completata.",
        "stage_error": "Si è verificato un errore:",
        "stage_continue": "Premere Invio per visualizzare le opzioni del backup oppure Esc per uscire e conservarlo.",
        "stage_continue_input": "Invio per continuare oppure Esc per uscire e conservare il backup: ",
        "stage_press_any_key": "Premere un tasto per uscire...",
        "stage_select": "Seleziona: ",
        "stage_invalid_choice": "Scelta non valida.",
        "stage_input_hint": "Inserire il numero o il nome di un'opzione.",
        "app_subtitle": "Pulizia del database fastresume di qBittorrent",
        "stage_application_folder": "Cartella dell'applicazione",
        "stage_profile": "Profilo qBittorrent",
    },
    "pt": {
        "language_selection_prompt": "Escolha seu idioma preferido:",
        "backup_option_delete": "Sim",
        "backup_option_delete_always": "Sim, sempre",
        "backup_option_keep": "Não",
        "backup_option_keep_never": "Não, nunca",
        "database_not_found": "Banco de dados não encontrado.",
        "qbittorrent_check_failed": "Não foi possível determinar se o qBittorrent está em execução.",
        "language_not_saved": "Não foi possível salvar a preferência de idioma.",
        "instance_already_running": "Outra instância já está em execução (PID: {pid}).",
        "instance_lock_failed": "Não foi possível criar ou obter o bloqueio do aplicativo.",
        "delete_backup_prompt": "Excluir o backup? (Mover para a Lixeira, se possível)",
        "stage_search": "Procurando bancos de dados do qBittorrent... Aguarde.",
        "stage_found": "Bancos de dados encontrados: {count}",
        "stage_choose": "Escolha o banco de dados para limpar:",
        "stage_hint": "Use as setas; Enter confirma e Esc sai.",
        "stage_qb_running": "O qBittorrent está em execução. O banco de dados ativo não pode ser alterado.",
        "stage_qb_close": "Feche o qBittorrent e escolha o banco de dados novamente.",
        "stage_check_space": "Verificando o espaço disponível em disco...",
        "stage_no_space": "Espaço livre insuficiente para o backup e a compactação do banco de dados.",
        "stage_space_values": "Tamanho do banco de dados com WAL: {database}; disponível: {available}.",
        "stage_space_required": "Espaço livre necessário (backup + compactação + margem de segurança): {required}.",
        "stage_space_retry": "Libere espaço e pressione Enter para verificar novamente. Esc para sair.",
        "stage_space_input": "Pressione Enter para verificar novamente ou digite esc para sair: ",
        "stage_space_cancelled": "Operação cancelada. Nenhum backup foi criado.",
        "stage_backup": "Criando backup do banco de dados...",
        "stage_backup_progress": "Páginas copiadas: {done}/{total} ({percent:.1f}%)",
        "stage_backup_done": "Backup criado:",
        "stage_backup_location": "Arquivo de backup: {path}",
        "stage_backup_size": "Tamanho: {size}",
        "stage_cleaning": "Limpando o banco de dados. Aguarde.",
        "stage_cleaning_activity": "SQLite VACUUM está em execução...",
        "stage_cleaned": "Banco de dados limpo com sucesso.",
        "stage_before": "Antes: {size}",
        "stage_after": "Depois: {size}",
        "stage_freed": "Espaço recuperado: {size}",
        "stage_backup_failed": "Falha na limpeza; o backup foi mantido.",
        "stage_backup_deleted": "Backup excluído.",
        "stage_backup_kept": "Backup mantido: {path}",
        "stage_cancelled": "Operação cancelada.",
        "stage_finished": "Trabalho concluído.",
        "stage_error": "Ocorreu um erro:",
        "stage_continue": "Pressione Enter para ver as opções de backup ou Esc para sair e manter o backup.",
        "stage_continue_input": "Enter para continuar ou Esc para sair e manter o backup: ",
        "stage_press_any_key": "Pressione qualquer tecla para sair...",
        "stage_select": "Selecionar: ",
        "stage_invalid_choice": "Opção inválida.",
        "stage_input_hint": "Digite o número ou o nome de uma opção.",
        "app_subtitle": "Ferramenta de limpeza do banco fastresume do qBittorrent",
        "stage_application_folder": "Pasta do aplicativo",
        "stage_profile": "Perfil do qBittorrent",
    },
    "zh": {
        "language_selection_prompt": "请选择首选语言：",
        "backup_option_delete": "是",
        "backup_option_delete_always": "是，总是",
        "backup_option_keep": "否",
        "backup_option_keep_never": "否，从不",
        "database_not_found": "未找到数据库。",
        "qbittorrent_check_failed": "无法确定 qBittorrent 是否正在运行。",
        "language_not_saved": "无法保存语言设置。",
        "instance_already_running": "另一个程序实例正在运行（PID：{pid}）。",
        "instance_lock_failed": "无法创建或获取程序锁。",
        "delete_backup_prompt": "删除备份？（如可行，将其移至回收站）",
        "stage_search": "正在查找 qBittorrent 数据库……请稍候。",
        "stage_found": "找到数据库：{count}",
        "stage_choose": "选择要清理的数据库：",
        "stage_hint": "使用方向键移动，按 Enter 确认，按 Esc 退出。",
        "stage_qb_running": "qBittorrent 正在运行，无法修改正在使用的数据库。",
        "stage_qb_close": "请关闭 qBittorrent，然后重新选择数据库。",
        "stage_check_space": "正在检查可用磁盘空间……",
        "stage_no_space": "磁盘空间不足，无法创建备份并压缩数据库。",
        "stage_space_values": "数据库（含 WAL）大小：{database}；可用空间：{available}。",
        "stage_space_required": "所需可用空间（备份 + 压缩 + 安全余量）：{required}。",
        "stage_space_retry": "请释放磁盘空间，然后按 Enter 重新检查。按 Esc 退出。",
        "stage_space_input": "按 Enter 重新检查，或输入 esc 退出：",
        "stage_space_cancelled": "操作已取消。未创建备份。",
        "stage_backup": "正在创建数据库备份……",
        "stage_backup_progress": "已复制页面：{done}/{total}（{percent:.1f}%）",
        "stage_backup_done": "备份已创建：",
        "stage_backup_location": "备份文件：{path}",
        "stage_backup_size": "大小：{size}",
        "stage_cleaning": "正在清理数据库，请稍候。",
        "stage_cleaning_activity": "SQLite VACUUM 正在运行……",
        "stage_cleaned": "数据库清理成功。",
        "stage_before": "清理前：{size}",
        "stage_after": "清理后：{size}",
        "stage_freed": "释放空间：{size}",
        "stage_backup_failed": "清理失败；备份已保留。",
        "stage_backup_deleted": "备份已删除。",
        "stage_backup_kept": "备份已保留：{path}",
        "stage_cancelled": "操作已取消。",
        "stage_finished": "操作已完成。",
        "stage_error": "发生错误：",
        "stage_continue": "按 Enter 查看备份选项，或按 Esc 退出并保留备份。",
        "stage_continue_input": "按 Enter 继续，或按 Esc 退出并保留备份：",
        "stage_press_any_key": "按任意键退出……",
        "stage_select": "选择：",
        "stage_invalid_choice": "选择无效。",
        "stage_input_hint": "请输入选项编号或名称。",
        "app_subtitle": "qBittorrent fastresume 数据库清理工具",
        "stage_application_folder": "程序目录",
        "stage_profile": "qBittorrent 配置文件",
    },
    "zt": {
        "language_selection_prompt": "請選擇偏好的語言：",
        "backup_option_delete": "是",
        "backup_option_delete_always": "是，永遠",
        "backup_option_keep": "否",
        "backup_option_keep_never": "否，從不",
        "database_not_found": "找不到資料庫。",
        "qbittorrent_check_failed": "無法判斷 qBittorrent 是否正在執行。",
        "language_not_saved": "無法儲存語言設定。",
        "instance_already_running": "另一個程式執行個體已在執行（PID：{pid}）。",
        "instance_lock_failed": "無法建立或取得程式鎖定。",
        "delete_backup_prompt": "刪除備份？（如可行，移至資源回收筒）",
        "stage_search": "正在搜尋 qBittorrent 資料庫……請稍候。",
        "stage_found": "找到資料庫：{count}",
        "stage_choose": "選擇要清理的資料庫：",
        "stage_hint": "使用方向鍵移動，按 Enter 確認，按 Esc 離開。",
        "stage_qb_running": "qBittorrent 正在執行，無法修改使用中的資料庫。",
        "stage_qb_close": "請關閉 qBittorrent，然後重新選擇資料庫。",
        "stage_check_space": "正在檢查可用磁碟空間……",
        "stage_no_space": "可用磁碟空間不足，無法備份及壓縮資料庫。",
        "stage_space_values": "資料庫（含 WAL）大小：{database}；可用空間：{available}。",
        "stage_space_required": "所需可用空間（備份 + 壓縮 + 安全餘裕）：{required}。",
        "stage_space_retry": "請釋放磁碟空間，再按 Enter 重新檢查。按 Esc 離開。",
        "stage_space_input": "按 Enter 重新檢查，或輸入 esc 離開：",
        "stage_space_cancelled": "操作已取消。未建立備份。",
        "stage_backup": "正在建立資料庫備份……",
        "stage_backup_progress": "已複製頁面：{done}/{total}（{percent:.1f}%）",
        "stage_backup_done": "備份已建立：",
        "stage_backup_location": "備份檔案：{path}",
        "stage_backup_size": "大小：{size}",
        "stage_cleaning": "正在清理資料庫，請稍候。",
        "stage_cleaning_activity": "SQLite VACUUM 正在執行……",
        "stage_cleaned": "資料庫已成功清理。",
        "stage_before": "清理前：{size}",
        "stage_after": "清理後：{size}",
        "stage_freed": "釋放空間：{size}",
        "stage_backup_failed": "清理失敗；備份已保留。",
        "stage_backup_deleted": "備份已刪除。",
        "stage_backup_kept": "備份已保留：{path}",
        "stage_cancelled": "操作已取消。",
        "stage_finished": "作業已完成。",
        "stage_error": "發生錯誤：",
        "stage_continue": "按 Enter 檢視備份選項，或按 Esc 離開並保留備份。",
        "stage_continue_input": "按 Enter 繼續，或按 Esc 離開並保留備份：",
        "stage_press_any_key": "按任意鍵離開……",
        "stage_select": "選擇：",
        "stage_invalid_choice": "選擇無效。",
        "stage_input_hint": "請輸入選項編號或名稱。",
        "app_subtitle": "qBittorrent fastresume 資料庫清理工具",
        "stage_application_folder": "程式資料夾",
        "stage_profile": "qBittorrent 設定檔",
    },
    "ja": {
        "language_selection_prompt": "使用する言語を選択してください：",
        "backup_option_delete": "はい",
        "backup_option_delete_always": "はい、常に",
        "backup_option_keep": "いいえ",
        "backup_option_keep_never": "いいえ、決して",
        "database_not_found": "データベースが見つかりません。",
        "qbittorrent_check_failed": "qBittorrent の実行状態を確認できません。",
        "language_not_saved": "言語設定を保存できませんでした。",
        "instance_already_running": "別のインスタンスがすでに実行中です（PID: {pid}）。",
        "instance_lock_failed": "アプリケーションロックを作成または取得できません。",
        "delete_backup_prompt": "バックアップを削除しますか？（可能な場合はごみ箱へ移動）",
        "stage_search": "qBittorrent のデータベースを検索しています... お待ちください。",
        "stage_found": "見つかったデータベース: {count}",
        "stage_choose": "クリーンアップするデータベースを選択してください:",
        "stage_hint": "矢印キーで移動、Enter で確定、Esc で終了します。",
        "stage_qb_running": "qBittorrent が実行中です。使用中のデータベースは変更できません。",
        "stage_qb_close": "qBittorrent を終了してから、データベースを再選択してください。",
        "stage_check_space": "ディスクの空き容量を確認しています...",
        "stage_no_space": "バックアップとデータベース圧縮に必要な空き容量がありません。",
        "stage_space_values": "WAL を含むデータベース容量: {database}；空き容量: {available}。",
        "stage_space_required": "必要な空き容量（バックアップ + 圧縮 + 安全余裕）: {required}。",
        "stage_space_retry": "空き容量を確保して Enter で再確認してください。Esc で終了します。",
        "stage_space_input": "Enter で再確認、終了するには esc と入力してください: ",
        "stage_space_cancelled": "操作をキャンセルしました。バックアップは作成されていません。",
        "stage_backup": "データベースのバックアップを作成しています...",
        "stage_backup_progress": "コピーしたページ: {done}/{total}（{percent:.1f}%）",
        "stage_backup_done": "バックアップを作成しました:",
        "stage_backup_location": "バックアップファイル: {path}",
        "stage_backup_size": "サイズ: {size}",
        "stage_cleaning": "データベースをクリーンアップしています。お待ちください。",
        "stage_cleaning_activity": "SQLite VACUUM を実行中...",
        "stage_cleaned": "データベースを正常にクリーンアップしました。",
        "stage_before": "実行前: {size}",
        "stage_after": "実行後: {size}",
        "stage_freed": "解放した容量: {size}",
        "stage_backup_failed": "クリーンアップに失敗しました。バックアップは保持されています。",
        "stage_backup_deleted": "バックアップを削除しました。",
        "stage_backup_kept": "バックアップを保持しました: {path}",
        "stage_cancelled": "操作をキャンセルしました。",
        "stage_finished": "処理が完了しました。",
        "stage_error": "エラーが発生しました:",
        "stage_continue": "Enter でバックアップのオプションへ進みます。Esc で終了してバックアップを保持します。",
        "stage_continue_input": "Enter で続行、Esc で終了してバックアップを保持: ",
        "stage_press_any_key": "終了するには何かキーを押してください...",
        "stage_select": "選択: ",
        "stage_invalid_choice": "無効な選択です。",
        "stage_input_hint": "番号またはオプション名を入力してください。",
        "app_subtitle": "qBittorrent fastresume データベースクリーナー",
        "stage_application_folder": "アプリケーションフォルダー",
        "stage_profile": "qBittorrent プロファイル",
    },
    "ko": {
        "language_selection_prompt": "선호하는 언어를 선택하세요:",
        "backup_option_delete": "예",
        "backup_option_delete_always": "예, 항상",
        "backup_option_keep": "아니요",
        "backup_option_keep_never": "아니요, 결코",
        "database_not_found": "데이터베이스를 찾을 수 없습니다.",
        "qbittorrent_check_failed": "qBittorrent 실행 여부를 확인할 수 없습니다.",
        "language_not_saved": "언어 설정을 저장하지 못했습니다.",
        "instance_already_running": "다른 인스턴스가 이미 실행 중입니다(PID: {pid}).",
        "instance_lock_failed": "애플리케이션 잠금을 만들거나 획득할 수 없습니다.",
        "delete_backup_prompt": "백업을 삭제하시겠습니까? (가능하면 휴지통으로 이동)",
        "stage_search": "qBittorrent 데이터베이스를 검색하는 중입니다... 잠시 기다리세요.",
        "stage_found": "찾은 데이터베이스: {count}",
        "stage_choose": "정리할 데이터베이스를 선택하세요:",
        "stage_hint": "화살표 키로 이동, Enter로 확인, Esc로 종료합니다.",
        "stage_qb_running": "qBittorrent가 실행 중입니다. 사용 중인 데이터베이스는 수정할 수 없습니다.",
        "stage_qb_close": "qBittorrent를 종료한 다음 데이터베이스를 다시 선택하세요.",
        "stage_check_space": "사용 가능한 디스크 공간을 확인하는 중...",
        "stage_no_space": "백업 및 데이터베이스 압축을 위한 디스크 공간이 부족합니다.",
        "stage_space_values": "WAL을 포함한 데이터베이스 크기: {database}; 사용 가능: {available}.",
        "stage_space_required": "필요한 여유 공간(백업 + 압축 + 안전 여유): {required}.",
        "stage_space_retry": "디스크 공간을 확보한 뒤 Enter를 눌러 다시 확인하세요. Esc를 누르면 종료합니다.",
        "stage_space_input": "Enter를 눌러 다시 확인하거나 esc를 입력해 종료: ",
        "stage_space_cancelled": "작업이 취소되었습니다. 백업은 생성되지 않았습니다.",
        "stage_backup": "데이터베이스 백업을 만드는 중...",
        "stage_backup_progress": "복사된 페이지: {done}/{total} ({percent:.1f}%)",
        "stage_backup_done": "백업 생성 완료:",
        "stage_backup_location": "백업 파일: {path}",
        "stage_backup_size": "크기: {size}",
        "stage_cleaning": "데이터베이스를 정리하는 중입니다. 잠시 기다리세요.",
        "stage_cleaning_activity": "SQLite VACUUM 실행 중...",
        "stage_cleaned": "데이터베이스 정리가 완료되었습니다.",
        "stage_before": "이전: {size}",
        "stage_after": "이후: {size}",
        "stage_freed": "확보한 공간: {size}",
        "stage_backup_failed": "정리에 실패했습니다. 백업은 보존되었습니다.",
        "stage_backup_deleted": "백업을 삭제했습니다.",
        "stage_backup_kept": "백업을 보존했습니다: {path}",
        "stage_cancelled": "작업이 취소되었습니다.",
        "stage_finished": "작업이 완료되었습니다.",
        "stage_error": "오류가 발생했습니다:",
        "stage_continue": "Enter를 눌러 백업 옵션으로 이동하거나 Esc를 눌러 종료하고 백업을 보존하세요.",
        "stage_continue_input": "계속하려면 Enter, 종료하고 백업을 보존하려면 Esc: ",
        "stage_press_any_key": "종료하려면 아무 키나 누르세요...",
        "stage_select": "선택: ",
        "stage_invalid_choice": "잘못된 선택입니다.",
        "stage_input_hint": "옵션 번호 또는 이름을 입력하세요.",
        "app_subtitle": "qBittorrent fastresume 데이터베이스 정리 도구",
        "stage_application_folder": "애플리케이션 폴더",
        "stage_profile": "qBittorrent 프로필",
    },
    "ar": {
        "language_selection_prompt": "اختر لغتك المفضلة:",
        "backup_option_delete": "نعم",
        "backup_option_delete_always": "نعم، دائمًا",
        "backup_option_keep": "لا",
        "backup_option_keep_never": "لا، أبدًا",
        "database_not_found": "لم يتم العثور على قاعدة البيانات.",
        "qbittorrent_check_failed": "تعذّر تحديد ما إذا كان qBittorrent قيد التشغيل.",
        "language_not_saved": "تعذّر حفظ إعداد اللغة.",
        "instance_already_running": "هناك نسخة أخرى قيد التشغيل بالفعل (PID: {pid}).",
        "instance_lock_failed": "تعذّر إنشاء قفل التطبيق أو الحصول عليه.",
        "delete_backup_prompt": "هل تريد حذف النسخة الاحتياطية؟ (نقلها إلى سلة المحذوفات إن أمكن)",
        "stage_search": "جارٍ البحث عن قواعد بيانات qBittorrent... يُرجى الانتظار.",
        "stage_found": "قواعد البيانات التي تم العثور عليها: {count}",
        "stage_choose": "اختر قاعدة البيانات المراد تنظيفها:",
        "stage_hint": "استخدم الأسهم للتنقل، Enter للتأكيد، وEsc للخروج.",
        "stage_qb_running": "qBittorrent قيد التشغيل. لا يمكن تعديل قاعدة البيانات النشطة.",
        "stage_qb_close": "أغلق qBittorrent ثم اختر قاعدة البيانات مرة أخرى.",
        "stage_check_space": "جارٍ التحقق من مساحة القرص المتاحة...",
        "stage_no_space": "لا توجد مساحة كافية للنسخ الاحتياطي وضغط قاعدة البيانات.",
        "stage_space_values": "حجم قاعدة البيانات مع WAL: {database}؛ المساحة المتاحة: {available}.",
        "stage_space_required": "المساحة الحرة المطلوبة (نسخة احتياطية + ضغط + هامش أمان): {required}.",
        "stage_space_retry": "حرّر مساحة ثم اضغط Enter لإعادة الفحص. اضغط Esc للخروج.",
        "stage_space_input": "اضغط Enter لإعادة الفحص، أو اكتب esc للخروج: ",
        "stage_space_cancelled": "تم إلغاء العملية. لم يتم إنشاء نسخة احتياطية.",
        "stage_backup": "جارٍ إنشاء نسخة احتياطية من قاعدة البيانات...",
        "stage_backup_progress": "الصفحات المنسوخة: {done}/{total} ({percent:.1f}%)",
        "stage_backup_done": "تم إنشاء النسخة الاحتياطية:",
        "stage_backup_location": "ملف النسخة الاحتياطية: {path}",
        "stage_backup_size": "الحجم: {size}",
        "stage_cleaning": "جارٍ تنظيف قاعدة البيانات. يُرجى الانتظار.",
        "stage_cleaning_activity": "SQLite VACUUM قيد التشغيل...",
        "stage_cleaned": "تم تنظيف قاعدة البيانات بنجاح.",
        "stage_before": "قبل: {size}",
        "stage_after": "بعد: {size}",
        "stage_freed": "المساحة المستعادة: {size}",
        "stage_backup_failed": "فشل التنظيف؛ تم الاحتفاظ بالنسخة الاحتياطية.",
        "stage_backup_deleted": "تم حذف النسخة الاحتياطية.",
        "stage_backup_kept": "تم الاحتفاظ بالنسخة الاحتياطية: {path}",
        "stage_cancelled": "تم إلغاء العملية.",
        "stage_finished": "اكتمل العمل.",
        "stage_error": "حدث خطأ:",
        "stage_continue": "اضغط Enter للانتقال إلى خيارات النسخ الاحتياطي، أو Esc للخروج والاحتفاظ بالنسخة.",
        "stage_continue_input": "Enter للمتابعة، أو Esc للخروج والاحتفاظ بالنسخة الاحتياطية: ",
        "stage_press_any_key": "اضغط أي مفتاح للخروج...",
        "stage_select": "اختيار: ",
        "stage_invalid_choice": "اختيار غير صالح.",
        "stage_input_hint": "أدخل رقم الخيار أو اسمه.",
        "app_subtitle": "أداة تنظيف قاعدة بيانات fastresume في qBittorrent",
        "stage_application_folder": "مجلد التطبيق",
        "stage_profile": "ملف تعريف qBittorrent",
    },
    "hi": {
        "language_selection_prompt": "अपनी पसंदीदा भाषा चुनें:",
        "backup_option_delete": "हाँ",
        "backup_option_delete_always": "हाँ, हमेशा",
        "backup_option_keep": "नहीं",
        "backup_option_keep_never": "नहीं, कभी नहीं",
        "database_not_found": "डेटाबेस नहीं मिला।",
        "qbittorrent_check_failed": "यह पता नहीं लगाया जा सका कि qBittorrent चल रहा है या नहीं।",
        "language_not_saved": "भाषा सेटिंग सहेजी नहीं जा सकी।",
        "instance_already_running": "एक अन्य इंस्टेंस पहले से चल रहा है (PID: {pid})।",
        "instance_lock_failed": "एप्लिकेशन लॉक बनाया या प्राप्त नहीं किया जा सका।",
        "delete_backup_prompt": "बैकअप हटाएँ? (संभव हो तो रीसायकल बिन में भेजें)",
        "stage_search": "qBittorrent डेटाबेस खोजे जा रहे हैं... कृपया प्रतीक्षा करें।",
        "stage_found": "मिले हुए डेटाबेस: {count}",
        "stage_choose": "साफ करने के लिए डेटाबेस चुनें:",
        "stage_hint": "तीर कुंजियों से जाएँ, Enter से पुष्टि करें, Esc से बाहर निकलें।",
        "stage_qb_running": "qBittorrent चल रहा है। सक्रिय डेटाबेस में बदलाव नहीं किया जा सकता।",
        "stage_qb_close": "qBittorrent बंद करें, फिर डेटाबेस दोबारा चुनें।",
        "stage_check_space": "उपलब्ध डिस्क स्थान जाँचा जा रहा है...",
        "stage_no_space": "बैकअप और डेटाबेस संपीड़न के लिए पर्याप्त डिस्क स्थान नहीं है।",
        "stage_space_values": "WAL सहित डेटाबेस का आकार: {database}; उपलब्ध स्थान: {available}।",
        "stage_space_required": "आवश्यक खाली स्थान (बैकअप + संपीड़न + सुरक्षा मार्जिन): {required}।",
        "stage_space_retry": "डिस्क स्थान खाली करें और फिर से जाँचने के लिए Enter दबाएँ। बाहर निकलने के लिए Esc दबाएँ।",
        "stage_space_input": "फिर से जाँचने के लिए Enter दबाएँ या बाहर निकलने के लिए esc लिखें: ",
        "stage_space_cancelled": "ऑपरेशन रद्द हुआ। कोई बैकअप नहीं बनाया गया।",
        "stage_backup": "डेटाबेस बैकअप बनाया जा रहा है...",
        "stage_backup_progress": "कॉपी किए गए पृष्ठ: {done}/{total} ({percent:.1f}%)",
        "stage_backup_done": "बैकअप बन गया:",
        "stage_backup_location": "बैकअप फ़ाइल: {path}",
        "stage_backup_size": "आकार: {size}",
        "stage_cleaning": "डेटाबेस साफ किया जा रहा है। कृपया प्रतीक्षा करें।",
        "stage_cleaning_activity": "SQLite VACUUM चल रहा है...",
        "stage_cleaned": "डेटाबेस सफलतापूर्वक साफ हुआ।",
        "stage_before": "पहले: {size}",
        "stage_after": "बाद में: {size}",
        "stage_freed": "खाली हुई जगह: {size}",
        "stage_backup_failed": "सफाई विफल हुई; बैकअप सुरक्षित रखा गया।",
        "stage_backup_deleted": "बैकअप हटाया गया।",
        "stage_backup_kept": "बैकअप सुरक्षित रखा गया: {path}",
        "stage_cancelled": "ऑपरेशन रद्द हुआ।",
        "stage_finished": "काम पूरा हुआ।",
        "stage_error": "एक त्रुटि हुई:",
        "stage_continue": "बैकअप विकल्पों पर जाने के लिए Enter दबाएँ, या बाहर निकलकर बैकअप रखने के लिए Esc दबाएँ।",
        "stage_continue_input": "जारी रखने के लिए Enter, या बाहर निकलकर बैकअप रखने के लिए Esc: ",
        "stage_press_any_key": "बाहर निकलने के लिए कोई भी कुंजी दबाएँ...",
        "stage_select": "चुनें: ",
        "stage_invalid_choice": "अमान्य विकल्प।",
        "stage_input_hint": "विकल्प का नंबर या नाम दर्ज करें।",
        "app_subtitle": "qBittorrent fastresume डेटाबेस क्लीनर",
        "stage_application_folder": "एप्लिकेशन फ़ोल्डर",
        "stage_profile": "qBittorrent प्रोफ़ाइल",
    },
    "nl": {
        "language_selection_prompt": "Kies je voorkeurstaal:",
        "backup_option_delete": "Ja",
        "backup_option_delete_always": "Ja, altijd",
        "backup_option_keep": "Nee",
        "backup_option_keep_never": "Nee, nooit",
        "database_not_found": "Database niet gevonden.",
        "qbittorrent_check_failed": "Kan niet vaststellen of qBittorrent actief is.",
        "language_not_saved": "De taalinstelling kon niet worden opgeslagen.",
        "instance_already_running": "Er draait al een andere instantie (PID: {pid}).",
        "instance_lock_failed": "De toepassingsvergrendeling kan niet worden gemaakt of verkregen.",
        "delete_backup_prompt": "Back-up verwijderen? (Verplaats indien mogelijk naar de Prullenbak)",
        "stage_search": "Zoeken naar qBittorrent-databases... Even geduld.",
        "stage_found": "Gevonden databases: {count}",
        "stage_choose": "Kies de database om op te schonen:",
        "stage_hint": "Gebruik de pijltjestoetsen, Enter om te bevestigen, Esc om af te sluiten.",
        "stage_qb_running": "qBittorrent is actief. De actieve database kan niet worden gewijzigd.",
        "stage_qb_close": "Sluit qBittorrent en kies de database opnieuw.",
        "stage_check_space": "Beschikbare schijfruimte controleren...",
        "stage_no_space": "Onvoldoende schijfruimte voor back-up en databasecompressie.",
        "stage_space_values": "Databasegrootte inclusief WAL: {database}; beschikbaar: {available}.",
        "stage_space_required": "Benodigde vrije ruimte (back-up + compressie + veiligheidsmarge): {required}.",
        "stage_space_retry": "Maak schijfruimte vrij en druk op Enter om opnieuw te controleren. Esc om af te sluiten.",
        "stage_space_input": "Druk op Enter om opnieuw te controleren of typ esc om af te sluiten: ",
        "stage_space_cancelled": "Bewerking geannuleerd. Er is geen back-up gemaakt.",
        "stage_backup": "Databaseback-up maken...",
        "stage_backup_progress": "Gekopieerde pagina's: {done}/{total} ({percent:.1f}%)",
        "stage_backup_done": "Back-up gemaakt:",
        "stage_backup_location": "Back-upbestand: {path}",
        "stage_backup_size": "Grootte: {size}",
        "stage_cleaning": "Database opschonen. Even geduld.",
        "stage_cleaning_activity": "SQLite VACUUM wordt uitgevoerd...",
        "stage_cleaned": "Database succesvol opgeschoond.",
        "stage_before": "Voor: {size}",
        "stage_after": "Na: {size}",
        "stage_freed": "Vrijgekomen ruimte: {size}",
        "stage_backup_failed": "Opschonen mislukt; de back-up is bewaard.",
        "stage_backup_deleted": "Back-up verwijderd.",
        "stage_backup_kept": "Back-up bewaard: {path}",
        "stage_cancelled": "Bewerking geannuleerd.",
        "stage_finished": "Werk voltooid.",
        "stage_error": "Er is een fout opgetreden:",
        "stage_continue": "Druk op Enter voor de back-upopties of op Esc om af te sluiten en de back-up te bewaren.",
        "stage_continue_input": "Enter om door te gaan of Esc om af te sluiten en de back-up te bewaren: ",
        "stage_press_any_key": "Druk op een toets om af te sluiten...",
        "stage_select": "Selecteer: ",
        "stage_invalid_choice": "Ongeldige keuze.",
        "stage_input_hint": "Voer het nummer of de naam van een optie in.",
        "app_subtitle": "qBittorrent-fastresume-databaseopschoner",
        "stage_application_folder": "Toepassingsmap",
        "stage_profile": "qBittorrent-profiel",
    },
    "pl": {
        "language_selection_prompt": "Wybierz preferowany język:",
        "backup_option_delete": "Tak",
        "backup_option_delete_always": "Tak, zawsze",
        "backup_option_keep": "Nie",
        "backup_option_keep_never": "Nie, nigdy",
        "database_not_found": "Nie znaleziono bazy danych.",
        "qbittorrent_check_failed": "Nie można ustalić, czy qBittorrent jest uruchomiony.",
        "language_not_saved": "Nie można zapisać ustawienia języka.",
        "instance_already_running": "Inna instancja jest już uruchomiona (PID: {pid}).",
        "instance_lock_failed": "Nie można utworzyć blokady aplikacji ani jej uzyskać.",
        "delete_backup_prompt": "Usunąć kopię zapasową? (Jeśli to możliwe, przenieść do Kosza)",
        "stage_search": "Wyszukiwanie baz danych qBittorrent... Proszę czekać.",
        "stage_found": "Znalezione bazy danych: {count}",
        "stage_choose": "Wybierz bazę danych do oczyszczenia:",
        "stage_hint": "Użyj strzałek, Enter aby zatwierdzić, Esc aby wyjść.",
        "stage_qb_running": "qBittorrent jest uruchomiony. Aktywnej bazy danych nie można modyfikować.",
        "stage_qb_close": "Zamknij qBittorrent, a następnie ponownie wybierz bazę danych.",
        "stage_check_space": "Sprawdzanie dostępnego miejsca na dysku...",
        "stage_no_space": "Za mało miejsca na kopię zapasową i kompaktowanie bazy danych.",
        "stage_space_values": "Rozmiar bazy danych z WAL: {database}; dostępne: {available}.",
        "stage_space_required": "Wymagane wolne miejsce (kopia + kompaktowanie + margines bezpieczeństwa): {required}.",
        "stage_space_retry": "Zwolnij miejsce i naciśnij Enter, aby sprawdzić ponownie. Esc, aby wyjść.",
        "stage_space_input": "Naciśnij Enter, aby sprawdzić ponownie, lub wpisz esc, aby wyjść: ",
        "stage_space_cancelled": "Operacja anulowana. Kopia zapasowa nie została utworzona.",
        "stage_backup": "Tworzenie kopii zapasowej bazy danych...",
        "stage_backup_progress": "Skopiowane strony: {done}/{total} ({percent:.1f}%)",
        "stage_backup_done": "Utworzono kopię zapasową:",
        "stage_backup_location": "Plik kopii zapasowej: {path}",
        "stage_backup_size": "Rozmiar: {size}",
        "stage_cleaning": "Czyszczenie bazy danych. Proszę czekać.",
        "stage_cleaning_activity": "Trwa SQLite VACUUM...",
        "stage_cleaned": "Baza danych została pomyślnie oczyszczona.",
        "stage_before": "Przed: {size}",
        "stage_after": "Po: {size}",
        "stage_freed": "Odzyskane miejsce: {size}",
        "stage_backup_failed": "Czyszczenie nie powiodło się; kopia zapasowa została zachowana.",
        "stage_backup_deleted": "Usunięto kopię zapasową.",
        "stage_backup_kept": "Zachowano kopię zapasową: {path}",
        "stage_cancelled": "Operacja anulowana.",
        "stage_finished": "Praca zakończona.",
        "stage_error": "Wystąpił błąd:",
        "stage_continue": "Naciśnij Enter, aby przejść do opcji kopii zapasowej, lub Esc, aby wyjść i ją zachować.",
        "stage_continue_input": "Enter, aby kontynuować, lub Esc, aby wyjść i zachować kopię zapasową: ",
        "stage_press_any_key": "Naciśnij dowolny klawisz, aby wyjść...",
        "stage_select": "Wybierz: ",
        "stage_invalid_choice": "Nieprawidłowy wybór.",
        "stage_input_hint": "Wpisz numer lub nazwę opcji.",
        "app_subtitle": "Czyściciel bazy fastresume qBittorrent",
        "stage_application_folder": "Folder aplikacji",
        "stage_profile": "Profil qBittorrent",
    },
    "tr": {
        "language_selection_prompt": "Tercih ettiğiniz dili seçin:",
        "backup_option_delete": "Evet",
        "backup_option_delete_always": "Evet, her zaman",
        "backup_option_keep": "Hayır",
        "backup_option_keep_never": "Hayır, asla",
        "database_not_found": "Veritabanı bulunamadı.",
        "qbittorrent_check_failed": "qBittorrent uygulamasının çalışıp çalışmadığı belirlenemedi.",
        "language_not_saved": "Dil ayarı kaydedilemedi.",
        "instance_already_running": "Başka bir örnek zaten çalışıyor (PID: {pid}).",
        "instance_lock_failed": "Uygulama kilidi oluşturulamadı veya alınamadı.",
        "delete_backup_prompt": "Yedek silinsin mi? (Mümkünse Geri Dönüşüm Kutusu'na taşınır)",
        "stage_search": "qBittorrent veritabanları aranıyor... Lütfen bekleyin.",
        "stage_found": "Bulunan veritabanları: {count}",
        "stage_choose": "Temizlenecek veritabanını seçin:",
        "stage_hint": "Ok tuşlarıyla hareket edin, Enter ile onaylayın, Esc ile çıkın.",
        "stage_qb_running": "qBittorrent çalışıyor. Etkin veritabanı değiştirilemez.",
        "stage_qb_close": "qBittorrent uygulamasını kapatın ve veritabanını yeniden seçin.",
        "stage_check_space": "Kullanılabilir disk alanı denetleniyor...",
        "stage_no_space": "Yedekleme ve veritabanını sıkıştırma için yeterli boş alan yok.",
        "stage_space_values": "WAL dâhil veritabanı boyutu: {database}; kullanılabilir: {available}.",
        "stage_space_required": "Gerekli boş alan (yedek + sıkıştırma + güvenlik payı): {required}.",
        "stage_space_retry": "Diskte yer açın ve yeniden denetlemek için Enter'a basın. Çıkmak için Esc.",
        "stage_space_input": "Yeniden denetlemek için Enter'a basın veya çıkmak için esc yazın: ",
        "stage_space_cancelled": "İşlem iptal edildi. Yedek oluşturulmadı.",
        "stage_backup": "Veritabanı yedeği oluşturuluyor...",
        "stage_backup_progress": "Kopyalanan sayfalar: {done}/{total} ({percent:.1f}%)",
        "stage_backup_done": "Yedek oluşturuldu:",
        "stage_backup_location": "Yedek dosyası: {path}",
        "stage_backup_size": "Boyut: {size}",
        "stage_cleaning": "Veritabanı temizleniyor. Lütfen bekleyin.",
        "stage_cleaning_activity": "SQLite VACUUM çalışıyor...",
        "stage_cleaned": "Veritabanı başarıyla temizlendi.",
        "stage_before": "Önce: {size}",
        "stage_after": "Sonra: {size}",
        "stage_freed": "Kazanılan alan: {size}",
        "stage_backup_failed": "Temizleme başarısız oldu; yedek korundu.",
        "stage_backup_deleted": "Yedek silindi.",
        "stage_backup_kept": "Yedek korundu: {path}",
        "stage_cancelled": "İşlem iptal edildi.",
        "stage_finished": "İşlem tamamlandı.",
        "stage_error": "Bir hata oluştu:",
        "stage_continue": "Yedek seçeneklerine geçmek için Enter'a, çıkıp yedeği korumak için Esc'ye basın.",
        "stage_continue_input": "Devam etmek için Enter, çıkıp yedeği korumak için Esc: ",
        "stage_press_any_key": "Çıkmak için herhangi bir tuşa basın...",
        "stage_select": "Seç: ",
        "stage_invalid_choice": "Geçersiz seçim.",
        "stage_input_hint": "Bir seçeneğin numarasını veya adını girin.",
        "app_subtitle": "qBittorrent fastresume veritabanı temizleyici",
        "stage_application_folder": "Uygulama klasörü",
        "stage_profile": "qBittorrent profili",
    },
    "sv": {
        "language_selection_prompt": "Välj önskat språk:",
        "backup_option_delete": "Ja",
        "backup_option_delete_always": "Ja, alltid",
        "backup_option_keep": "Nej",
        "backup_option_keep_never": "Nej, aldrig",
        "database_not_found": "Databasen hittades inte.",
        "qbittorrent_check_failed": "Det går inte att avgöra om qBittorrent körs.",
        "language_not_saved": "Språkinställningen kunde inte sparas.",
        "instance_already_running": "En annan instans körs redan (PID: {pid}).",
        "instance_lock_failed": "Det gick inte att skapa eller få åtkomst till applåsningen.",
        "delete_backup_prompt": "Ta bort säkerhetskopian? (Flytta till papperskorgen om möjligt)",
        "stage_search": "Söker efter qBittorrent-databaser... Vänta.",
        "stage_found": "Hittade databaser: {count}",
        "stage_choose": "Välj databasen som ska rensas:",
        "stage_hint": "Använd piltangenterna, Enter för att bekräfta och Esc för att avsluta.",
        "stage_qb_running": "qBittorrent körs. Den aktiva databasen kan inte ändras.",
        "stage_qb_close": "Stäng qBittorrent och välj databasen igen.",
        "stage_check_space": "Kontrollerar tillgängligt diskutrymme...",
        "stage_no_space": "Det finns inte tillräckligt med utrymme för säkerhetskopiering och komprimering.",
        "stage_space_values": "Databasens storlek inklusive WAL: {database}; tillgängligt: {available}.",
        "stage_space_required": "Nödvändigt ledigt utrymme (säkerhetskopia + komprimering + säkerhetsmarginal): {required}.",
        "stage_space_retry": "Frigör diskutrymme och tryck på Enter för att kontrollera igen. Esc för att avsluta.",
        "stage_space_input": "Tryck på Enter för att kontrollera igen eller skriv esc för att avsluta: ",
        "stage_space_cancelled": "Åtgärden avbröts. Ingen säkerhetskopia skapades.",
        "stage_backup": "Skapar säkerhetskopia av databasen...",
        "stage_backup_progress": "Kopierade sidor: {done}/{total} ({percent:.1f} %)",
        "stage_backup_done": "Säkerhetskopia skapad:",
        "stage_backup_location": "Säkerhetskopiefil: {path}",
        "stage_backup_size": "Storlek: {size}",
        "stage_cleaning": "Rensar databasen. Vänta.",
        "stage_cleaning_activity": "SQLite VACUUM körs...",
        "stage_cleaned": "Databasen har rensats.",
        "stage_before": "Före: {size}",
        "stage_after": "Efter: {size}",
        "stage_freed": "Frigjort utrymme: {size}",
        "stage_backup_failed": "Rensningen misslyckades; säkerhetskopian behölls.",
        "stage_backup_deleted": "Säkerhetskopian togs bort.",
        "stage_backup_kept": "Säkerhetskopian behölls: {path}",
        "stage_cancelled": "Åtgärden avbröts.",
        "stage_finished": "Arbetet är klart.",
        "stage_error": "Ett fel inträffade:",
        "stage_continue": "Tryck på Enter för att gå till säkerhetskopieringsalternativen eller Esc för att avsluta och behålla kopian.",
        "stage_continue_input": "Enter för att fortsätta eller Esc för att avsluta och behålla säkerhetskopian: ",
        "stage_press_any_key": "Tryck på valfri tangent för att avsluta...",
        "stage_select": "Välj: ",
        "stage_invalid_choice": "Ogiltigt val.",
        "stage_input_hint": "Ange numret eller namnet på ett alternativ.",
        "app_subtitle": "Rensare för qBittorrents fastresume-databas",
        "stage_application_folder": "Programmapp",
        "stage_profile": "qBittorrent-profil",
    },
    "uk": {
        "language_selection_prompt": "Виберіть бажану мову:",
        "backup_option_delete": "Так",
        "backup_option_delete_always": "Так, завжди",
        "backup_option_keep": "Ні",
        "backup_option_keep_never": "Ні, ніколи",
        "database_not_found": "Базу даних не знайдено.",
        "qbittorrent_check_failed": "Не вдалося визначити, чи запущено qBittorrent.",
        "language_not_saved": "Не вдалося зберегти налаштування мови.",
        "instance_already_running": "Інший екземпляр програми вже запущено (PID: {pid}).",
        "instance_lock_failed": "Не вдалося створити блокування програми або отримати його.",
        "delete_backup_prompt": "Видалити резервну копію? (За можливості перемістити до кошика)",
        "stage_search": "Пошук баз даних qBittorrent... Зачекайте.",
        "stage_found": "Знайдено баз даних: {count}",
        "stage_choose": "Виберіть базу даних для очищення:",
        "stage_hint": "Переміщення стрілками, Enter — підтвердити, Esc — вийти.",
        "stage_qb_running": "qBittorrent запущено. Активну базу даних не можна змінювати.",
        "stage_qb_close": "Закрийте qBittorrent, а потім виберіть базу даних знову.",
        "stage_check_space": "Перевірка вільного місця на диску...",
        "stage_no_space": "Недостатньо місця для резервної копії та стиснення бази даних.",
        "stage_space_values": "Розмір бази разом із WAL: {database}; доступно: {available}.",
        "stage_space_required": "Потрібно вільного місця (резервна копія + стиснення + запас): {required}.",
        "stage_space_retry": "Звільніть місце та натисніть Enter для повторної перевірки. Esc — вихід.",
        "stage_space_input": "Натисніть Enter для повторної перевірки або введіть esc для виходу: ",
        "stage_space_cancelled": "Операцію скасовано. Резервну копію не створено.",
        "stage_backup": "Створення резервної копії бази даних...",
        "stage_backup_progress": "Скопійовано сторінок: {done}/{total} ({percent:.1f}%)",
        "stage_backup_done": "Резервну копію створено:",
        "stage_backup_location": "Файл резервної копії: {path}",
        "stage_backup_size": "Розмір: {size}",
        "stage_cleaning": "Очищення бази даних. Зачекайте.",
        "stage_cleaning_activity": "Виконується SQLite VACUUM...",
        "stage_cleaned": "Базу даних успішно очищено.",
        "stage_before": "До: {size}",
        "stage_after": "Після: {size}",
        "stage_freed": "Звільнено місця: {size}",
        "stage_backup_failed": "Не вдалося очистити базу; резервну копію збережено.",
        "stage_backup_deleted": "Резервну копію видалено.",
        "stage_backup_kept": "Резервну копію збережено: {path}",
        "stage_cancelled": "Операцію скасовано.",
        "stage_finished": "Роботу завершено.",
        "stage_error": "Сталася помилка:",
        "stage_continue": "Натисніть Enter, щоб перейти до параметрів резервної копії, або Esc, щоб вийти та зберегти її.",
        "stage_continue_input": "Enter — продовжити; Esc — вийти та зберегти резервну копію: ",
        "stage_press_any_key": "Натисніть будь-яку клавішу для виходу...",
        "stage_select": "Вибір: ",
        "stage_invalid_choice": "Неправильний вибір.",
        "stage_input_hint": "Введіть номер або назву варіанта.",
        "app_subtitle": "Очищувач бази fastresume qBittorrent",
        "stage_application_folder": "Папка програми",
        "stage_profile": "Профіль qBittorrent",
    },
    "cs": {
        "language_selection_prompt": "Vyberte preferovaný jazyk:",
        "backup_option_delete": "Ano",
        "backup_option_delete_always": "Ano, vždy",
        "backup_option_keep": "Ne",
        "backup_option_keep_never": "Ne, nikdy",
        "database_not_found": "Databáze nebyla nalezena.",
        "qbittorrent_check_failed": "Nelze zjistit, zda je qBittorrent spuštěn.",
        "language_not_saved": "Nastavení jazyka se nepodařilo uložit.",
        "instance_already_running": "Jiná instance již běží (PID: {pid}).",
        "instance_lock_failed": "Nelze vytvořit nebo získat zámek aplikace.",
        "delete_backup_prompt": "Smazat zálohu? (Pokud možno přesunout do Koše)",
        "stage_search": "Vyhledávání databází qBittorrent... Čekejte prosím.",
        "stage_found": "Nalezené databáze: {count}",
        "stage_choose": "Vyberte databázi k vyčištění:",
        "stage_hint": "Pohyb šipkami, Enter pro potvrzení, Esc pro ukončení.",
        "stage_qb_running": "qBittorrent běží. Aktivní databázi nelze upravovat.",
        "stage_qb_close": "Zavřete qBittorrent a znovu vyberte databázi.",
        "stage_check_space": "Kontrola dostupného místa na disku...",
        "stage_no_space": "Nedostatek místa pro zálohu a zmenšení databáze.",
        "stage_space_values": "Velikost databáze včetně WAL: {database}; dostupné: {available}.",
        "stage_space_required": "Požadované volné místo (záloha + kompakce + bezpečnostní rezerva): {required}.",
        "stage_space_retry": "Uvolněte místo a stisknutím Enter proveďte novou kontrolu. Esc ukončí program.",
        "stage_space_input": "Stiskněte Enter pro novou kontrolu nebo zadejte esc pro ukončení: ",
        "stage_space_cancelled": "Operace zrušena. Záloha nebyla vytvořena.",
        "stage_backup": "Vytváření zálohy databáze...",
        "stage_backup_progress": "Zkopírované stránky: {done}/{total} ({percent:.1f} %)",
        "stage_backup_done": "Záloha vytvořena:",
        "stage_backup_location": "Soubor zálohy: {path}",
        "stage_backup_size": "Velikost: {size}",
        "stage_cleaning": "Čištění databáze. Čekejte prosím.",
        "stage_cleaning_activity": "Probíhá SQLite VACUUM...",
        "stage_cleaned": "Databáze byla úspěšně vyčištěna.",
        "stage_before": "Před: {size}",
        "stage_after": "Po: {size}",
        "stage_freed": "Uvolněné místo: {size}",
        "stage_backup_failed": "Čištění se nezdařilo; záloha byla zachována.",
        "stage_backup_deleted": "Záloha odstraněna.",
        "stage_backup_kept": "Záloha zachována: {path}",
        "stage_cancelled": "Operace zrušena.",
        "stage_finished": "Hotovo.",
        "stage_error": "Došlo k chybě:",
        "stage_continue": "Stisknutím Enter zobrazíte možnosti zálohy, Esc ukončíte program a zálohu zachováte.",
        "stage_continue_input": "Enter pro pokračování nebo Esc pro ukončení a zachování zálohy: ",
        "stage_press_any_key": "Ukončete stisknutím libovolné klávesy...",
        "stage_select": "Vybrat: ",
        "stage_invalid_choice": "Neplatná volba.",
        "stage_input_hint": "Zadejte číslo nebo název možnosti.",
        "app_subtitle": "Čistič databáze fastresume qBittorrent",
        "stage_application_folder": "Složka aplikace",
        "stage_profile": "Profil qBittorrent",
    },
    "el": {
        "language_selection_prompt": "Επιλέξτε τη γλώσσα που προτιμάτε:",
        "backup_option_delete": "Ναι",
        "backup_option_delete_always": "Ναι, πάντα",
        "backup_option_keep": "Όχι",
        "backup_option_keep_never": "Όχι, ποτέ",
        "database_not_found": "Δεν βρέθηκε η βάση δεδομένων.",
        "qbittorrent_check_failed": "Δεν είναι δυνατός ο προσδιορισμός της κατάστασης του qBittorrent.",
        "language_not_saved": "Δεν ήταν δυνατή η αποθήκευση της ρύθμισης γλώσσας.",
        "instance_already_running": "Μια άλλη παρουσία εκτελείται ήδη (PID: {pid}).",
        "instance_lock_failed": "Δεν ήταν δυνατή η δημιουργία ή η απόκτηση κλειδώματος εφαρμογής.",
        "delete_backup_prompt": "Διαγραφή αντιγράφου ασφαλείας; (Μετακίνηση στον Κάδο αν είναι δυνατό)",
        "stage_search": "Αναζήτηση βάσεων δεδομένων qBittorrent... Περιμένετε.",
        "stage_found": "Βρέθηκαν βάσεις δεδομένων: {count}",
        "stage_choose": "Επιλέξτε τη βάση δεδομένων για καθαρισμό:",
        "stage_hint": "Χρησιμοποιήστε τα βέλη, Enter για επιβεβαίωση, Esc για έξοδο.",
        "stage_qb_running": "Το qBittorrent εκτελείται. Η ενεργή βάση δεδομένων δεν μπορεί να τροποποιηθεί.",
        "stage_qb_close": "Κλείστε το qBittorrent και επιλέξτε ξανά τη βάση δεδομένων.",
        "stage_check_space": "Έλεγχος διαθέσιμου χώρου στον δίσκο...",
        "stage_no_space": "Δεν υπάρχει αρκετός χώρος για αντίγραφο ασφαλείας και συμπίεση βάσης.",
        "stage_space_values": "Μέγεθος βάσης δεδομένων μαζί με WAL: {database}· διαθέσιμο: {available}.",
        "stage_space_required": "Απαιτούμενος ελεύθερος χώρος (αντίγραφο + συμπίεση + περιθώριο ασφαλείας): {required}.",
        "stage_space_retry": "Ελευθερώστε χώρο και πατήστε Enter για νέο έλεγχο. Esc για έξοδο.",
        "stage_space_input": "Πατήστε Enter για νέο έλεγχο ή πληκτρολογήστε esc για έξοδο: ",
        "stage_space_cancelled": "Η λειτουργία ακυρώθηκε. Δεν δημιουργήθηκε αντίγραφο ασφαλείας.",
        "stage_backup": "Δημιουργία αντιγράφου ασφαλείας βάσης δεδομένων...",
        "stage_backup_progress": "Αντιγραμμένες σελίδες: {done}/{total} ({percent:.1f}%)",
        "stage_backup_done": "Το αντίγραφο ασφαλείας δημιουργήθηκε:",
        "stage_backup_location": "Αρχείο αντιγράφου ασφαλείας: {path}",
        "stage_backup_size": "Μέγεθος: {size}",
        "stage_cleaning": "Καθαρισμός βάσης δεδομένων. Περιμένετε.",
        "stage_cleaning_activity": "Εκτελείται SQLite VACUUM...",
        "stage_cleaned": "Η βάση δεδομένων καθαρίστηκε με επιτυχία.",
        "stage_before": "Πριν: {size}",
        "stage_after": "Μετά: {size}",
        "stage_freed": "Χώρος που ελευθερώθηκε: {size}",
        "stage_backup_failed": "Ο καθαρισμός απέτυχε· το αντίγραφο ασφαλείας διατηρήθηκε.",
        "stage_backup_deleted": "Το αντίγραφο ασφαλείας διαγράφηκε.",
        "stage_backup_kept": "Το αντίγραφο ασφαλείας διατηρήθηκε: {path}",
        "stage_cancelled": "Η λειτουργία ακυρώθηκε.",
        "stage_finished": "Η εργασία ολοκληρώθηκε.",
        "stage_error": "Παρουσιάστηκε σφάλμα:",
        "stage_continue": "Πατήστε Enter για τις επιλογές αντιγράφου ασφαλείας ή Esc για έξοδο και διατήρησή του.",
        "stage_continue_input": "Enter για συνέχεια ή Esc για έξοδο και διατήρηση του αντιγράφου ασφαλείας: ",
        "stage_press_any_key": "Πατήστε οποιοδήποτε πλήκτρο για έξοδο...",
        "stage_select": "Επιλογή: ",
        "stage_invalid_choice": "Μη έγκυρη επιλογή.",
        "stage_input_hint": "Πληκτρολογήστε τον αριθμό ή το όνομα μιας επιλογής.",
        "app_subtitle": "Εργαλείο καθαρισμού βάσης fastresume του qBittorrent",
        "stage_application_folder": "Φάκελος εφαρμογής",
        "stage_profile": "Προφίλ qBittorrent",
    },
}

# Previous Chinese locale IDs are normalized for existing user configs.
LEGACY_LANGUAGE_CODES = {"zh-CN": "zh", "zh-TW": "zt"}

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
        location = translate("stage_application_folder") if is_app_database else translate("stage_profile")
        options.append(f"{location}: {path}")

    print(translate("stage_found").format(count=len(databases)))
    try:
        index = choose_from_list(
            translate("stage_choose"),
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
    if _isatty(sys.stdin) and _isatty(sys.stdout):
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

    fallback_tty = bool(_isatty(sys.stdin) and _isatty(sys.stdout))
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


def _isatty(stream) -> bool:
    """Return stream.isatty() when available.

    Redirected input and test streams may not implement isatty().
    """
    try:
        return bool(stream.isatty())
    except AttributeError:
        return False


def _menu_hint_key() -> str:
    """Return the translation key for the keyboard instructions of a menu."""
    stdin_is_tty = _isatty(sys.stdin)
    stdout_is_tty = _isatty(sys.stdout)
    has_arrow_menu = stdin_is_tty and stdout_is_tty and (sys.platform == "win32" or _arrow_keys_available())
    return "stage_hint" if has_arrow_menu else "stage_input_hint"


def _menu_lines(
    title: str,
    options: list[str],
    current: int | None = None,
    numbered: bool = True,
    title_fn=None,
    hint_fn=None,
) -> list[str]:
    if title_fn is not None:
        # A dynamic heading: switch to the currently highlighted option.
        if current is not None:
            lines = [title_fn(current)]
        else:
            lines = [title]
    else:
        lines = title.split("\n")
    for i, opt in enumerate(options, start=1):
        marker = ">" if current is not None and i - 1 == current else " "
        if numbered:
            lines.append(f"{marker} {i}. {opt}")
        else:
            lines.append(f"{marker} {opt}")
    lines.append("")
    if hint_fn is not None:
        hint_line = hint_fn(current)
    else:
        hint_line = translate(_menu_hint_key())
    lines.append(hint_line)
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
    title_fn=None,
    hint_fn=None,
) -> None:
    """Redraw the padded menu frame at its saved origin in one write."""
    frame = ["\x1b[u"]
    for line in _menu_lines(
        title,
        options,
        current=current,
        numbered=numbered,
        title_fn=title_fn,
        hint_fn=hint_fn,
    ):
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
    title: str,
    options: list[str],
    initial: int,
    numbered: bool = True,
    title_fn=None,
    hint_fn=None,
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
        _redraw_menu(
            title, options, index, numbered, width, title_fn, hint_fn
        )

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
    title: str,
    options: list[str],
    initial: int,
    numbered: bool = True,
    title_fn=None,
    hint_fn=None,
) -> int:
    import msvcrt

    vt_restore = _enable_windows_vt()
    if vt_restore is None:
        raise TerminalSetupError()
    index = initial
    width = _menu_render_width()

    def redraw() -> None:
        _redraw_menu(
            title, options, index, numbered, width, title_fn, hint_fn
        )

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
        if _isatty(sys.stdin) and _isatty(sys.stdout):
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
        print(translate("stage_input_hint"))

    show_menu()
    while True:
        try:
            raw = input(translate("stage_select")).strip()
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
        print(translate("stage_invalid_choice"))
        show_menu()


def choose_from_list(
    title: str,
    options: list[str],
    initial: int = 0,
    on_eof: str = "default",
    aliases: list[list[str]] | None = None,
    numbered: bool = True,
    title_fn=None,
    hint_fn=None,
) -> int:
    """Unified menu selection.

    Interactive (TTY + termios/tty on POSIX, msvcrt on Windows):
    arrow keys, Enter to confirm, Esc/Ctrl+C cancels.
    Otherwise falls back to a numbered text menu; on_eof controls
    EOF/empty behavior ("default" -> return initial, "cancel" -> raise).
    title_fn and hint_fn, when given, drive the heading and the
    keyboard-instruction line from the currently highlighted option.
    """
    if _isatty(sys.stdin) and _isatty(sys.stdout):
        try:
            if sys.platform == "win32":
                return _arrow_selection_windows(
                    title, options, initial, numbered, title_fn, hint_fn
                )
            if _arrow_keys_available():
                return _arrow_selection(
                    title, options, initial, numbered, title_fn, hint_fn
                )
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
    messages = TRANSLATIONS.get(
        _ACTIVE_LANGUAGE, TRANSLATIONS[TRANSLATION_FALLBACK]
    )
    labels = [messages[key] for key in BACKUP_OPTION_KEYS]
    options = list(labels)
    numbered = not (_isatty(sys.stdin) and _arrow_keys_available())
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


def _language_selection_title(options: list[str], current: int | None) -> str:
    """Return the prompt translated into the language of the highlighted option."""
    if current is not None and 0 <= current < len(options) and current < len(LANGUAGE_CHOICES):
        language_code = LANGUAGE_CHOICES[current][0]
    else:
        language_code = TRANSLATION_FALLBACK
    messages = TRANSLATIONS.get(
        language_code, TRANSLATIONS[TRANSLATION_FALLBACK]
    )
    return messages["language_selection_prompt"]


def _language_selection_hint(options: list[str], current: int | None) -> str:
    """Keyboard instructions for the language of the highlighted option."""
    if current is not None and 0 <= current < len(options):
        code = LANGUAGE_CHOICES[current][0]
    else:
        code = TRANSLATION_FALLBACK
    messages = TRANSLATIONS.get(code)
    if not messages:
        messages = TRANSLATIONS[TRANSLATION_FALLBACK]
    key = _menu_hint_key()
    if key in messages:
        return messages[key]
    return TRANSLATIONS[TRANSLATION_FALLBACK][key]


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
        "Choose preferred language:",
        options,
        initial=0,
        on_eof="default",
        aliases=aliases,
        numbered=False,
        title_fn=lambda current: _language_selection_title(options, current),
        hint_fn=lambda current: _language_selection_hint(options, current),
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
        self.interactive = bool(_isatty(sys.stdin) and _isatty(sys.stdout))
        if self.interactive:
            # The first-run language menu was rendered before this screen
            # existed. Return to the top and clear it so the persistent
            # application header starts at rows 1–3.
            sys.stdout.write("\x1b[H\x1b[2J")
            sys.stdout.flush()
        self.show_header()

    def show_header(self):
        sys.stdout.write(
            f"qbdbcleaner v{application_version()} ({build_date()})\n"
            f"{translate('app_subtitle')}\n"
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
        self.show(*lines, "", translate("stage_press_any_key"))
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
    # Load or run the language selection first, so the saved language is
    # active before the ApplicationScreen header renders its localized
    # subtitle.
    try:
        select_language()
    except SelectionCancelled:
        # The first-run language selection was cancelled; nothing was saved.
        return 0
    screen = ApplicationScreen()
    try:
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
                    "\n".join(menu_title_lines),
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
            translate("stage_backup_size").format(size=format_bytes(backup.stat().st_size)),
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
                translate("stage_backup_failed"),
                translate("stage_backup_location").format(path=backup),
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
            # Start the backup decision on a fresh screen, not beneath the results.
            screen.show()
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
        screen.finish(translate("stage_cancelled"))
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
