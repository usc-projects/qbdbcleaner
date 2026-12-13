# Changelog

All notable changes to qBittorrent Database Cleaner are documented here.

Version format: `MAJOR.MINOR.REVISION.BUILD` (see `VERSION`).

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
