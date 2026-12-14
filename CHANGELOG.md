# Changelog

All notable changes to qBittorrent Database Cleaner are documented here.

Version format: `MAJOR.MINOR.REVISION.BUILD` (see `VERSION`).

## [0.5.0.8]

### Changed

- Language selection menu no longer uses numeric prefixes; options are shown as codes with names (first item `en - English (default)`).
- Added a Windows backend for arrow-key menu selection using `msvcrt`; POSIX Esc handling now cancels immediately instead of waiting for extra bytes.
- `create_backup()` now uses the SQLite Backup API with a unique file name, so WAL-committed data is included and existing backups are never overwritten.

## [0.4.0.7]

### Changed

- Menu selection is now unified for the language prompt and the backup
  removal prompt; the interactive mode shows all options, highlights the
  current choice, redraws after arrow-key moves, and cancels on Esc/Ctrl+C.
- The text fallback shows the menu with numbers and an input instruction;
  invalid input re-displays the menu.
- Broken or invalid config files are handled safely; unknown language
  codes trigger a new selection; config write failures no longer crash.
- Only one backup is created (the one made by `create_backup()`); `clean_database()` no longer creates its own copy.
- Backup removal policy ("always"/"never") is persisted in the config and applied on later runs without asking again.
- EOF/Ctrl+C during the backup prompt keeps the backup (no deletion).

## [0.3.2.6]

### Changed

- Backup removal prompt options are now localized per selected language and
  shown without keys: Да / Да, всегда / Нет / Нет, всегда (order and labels
  changed accordingly).

## [0.3.1.5]

### Fixed

- Arrow-key selection is now used only on platforms that provide
  `termios`/`tty`; on Windows the language and backup prompts fall back to
  text input instead of crashing with `ModuleNotFoundError: termios`.

## [0.3.0.4]

### Changed

- Language selection now uses arrow-key navigation in interactive mode; all
  prompts (language and backup removal) are selection-based.
- All ~20 languages are offered with native-language names and translations;
  input accepts 2-letter codes (case-insensitive) or names in non-interactive
  mode; empty input defaults to English.
