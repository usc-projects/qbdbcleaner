# Changelog

## [0.6.6.22]

### Fixed

- The final exit prompt now asks for Enter or Esc, and only Enter or Esc exits the program.

## [0.6.5.21]

### Fixed

- Consolidated all 20 locales into complete, named translation dictionaries; removed obsolete partial dictionaries and positional translation arrays.
- Corrected translation wording in the German, Dutch, Spanish, Italian, Turkish, and Ukrainian UI.
- Updated package filename examples in the README to use a version placeholder.
- The qBittorrent process-detection error now uses the shared translation catalog, so the message follows the active language.

## [0.6.4.20]

### Fixed

- The first-run language selector now translates its heading into the language currently highlighted by the selection marker; language names remain in their native forms.

## [0.6.3.19]

### Fixed

- Clear the first-run language menu before rendering the persistent application header, keeping the header at the top of the terminal.

## [0.6.2.18]

### Fixed

- Fixed the generated translation merge loop; the application now starts and all supported language tables load.
- Menu and input handling no longer require stdin and stdout to have an `isatty` method; redirected input and test streams are handled safely.
- The keyboard instructions follow the currently highlighted language; language names in the list keep their native names.
- The saved language is loaded and activated before the application header is rendered, so the localized header subtitle matches the selected language.

## [0.6.1.17]

### Fixed

- Changed the first-run prompt to “Choose preferred language:”.
- Cleared the results screen before displaying the backup decision menu and removed its leading blank line.
- Completed the application screens, menu fallback, error messages, and application subtitle in all 20 offered languages.
- Added automated checks for translation coverage and formatting placeholders across all supported languages.
- Localized the legacy database-selection helper as well as the main application flow.

## [0.6.0.16]

### Changed

- Reworked the terminal screens to show only user-facing prompts; internal stage numbers and planning labels are no longer displayed.
- Removed the redundant language heading and spaced the database count from the database selector.
- Added a deliberate pause on the results screen so the before/after sizes and reclaimed space remain visible before the backup decision.
- Throttled backup progress updates to reduce flicker while retaining page counts and percentage.
- Changed the build date to a readable day-month-year format, for example `15 Dec 2026`.
- Updated the backup wording to refer to the Windows Recycle Bin and separated the question from the options.
- Added the current Windows qBittorrent SQLite database location under `%LOCALAPPDATA%\\qBittorrent\\torrents.db`, retaining `BT_backup` as a legacy fallback.
- Replaced the separate manual release and test workflows with one automatic workflow: pushes and pull requests run cross-platform tests and Nuitka build checks; version tags publish all platform packages.


## [0.5.0.15]

### Changed

- qBittorrent process checks apply only to the live profile database; a standalone database beside the executable can be cleaned while qBittorrent is running.
- When the live profile database is active, the warning remains visible above the database selector so the user can choose again after closing qBittorrent.
- Disk-space preflight now includes the database and WAL footprint, space for the backup and VACUUM work file, and a safety margin.
- When space is insufficient, the program stays on stage 2 and waits for Enter to recheck or Esc to exit; it does not create a backup until the check passes.
- The text-input fallback shows a visible prompt, while the interactive path reads Enter/Esc without echoing input.


## [0.5.0.14]

### Changed

- Rebuilt startup as explicit stages: language, visible database discovery, mandatory database choice, qBittorrent activity check, disk-space preflight, backup, cleaning, results, backup decision, and exit.
- A single discovered database is never selected automatically. If the live profile database is in use, selection returns to the database menu.
- Added a persistent three-line application header and replaceable stage area; the final screen waits for a key.
- Added backup page progress, a VACUUM activity indicator, and before/after/reclaimed size reporting.
- Backup creation is refused when available disk space is below the estimated requirement.
- Release title and versioned platform ZIP asset names now follow the qbdbcleaner naming convention.


## [0.5.0.13]

### Changed

- The Nuitka onefile cache is kept in a persistent `bin` directory beside the executable.
- Application settings are stored in `data/qbdbcleaner.json`; existing root-level settings are migrated on read.
- Added a cross-platform single-instance lock in `data/qbdbcleaner.lock`. The operating system releases the lock after a crash, and the next run replaces the saved PID.
- The application directory is resolved through Nuitka's `__compiled__.containing_dir`, so onefile extraction paths are not mistaken for the executable directory.


## [0.5.0.12]

### Fixed

- Pressing Esc in the language menu now exits immediately instead of selecting English and continuing startup.
- The interactive menu hides the blinking caret while active and separates the keyboard instructions from the options with a blank line. Cursor navigation is used only when both input and output are terminals.
- Database discovery checks the application folder first and then the default qBittorrent user-profile location. If both are found, the user chooses which database to clean.
- qBittorrent process detection is applied only when the selected database is the live profile database. A standalone database beside the cleaner can be compacted while qBittorrent is running.

## [0.5.0.11]

### Fixed

- Language selection now shows only native language names; language codes (including `zh` and `zt`) remain accepted as text-input aliases. Existing `zh-CN` / `zh-TW` settings are migrated automatically.
- Interactive menus redraw at one saved cursor position instead of clearing the screen and moving downward. Each row is clipped to the terminal width (maximum 100 columns) and padded to erase remnants from the previous frame.
- Windows qBittorrent detection reads `tasklist` output as bytes, avoiding UnicodeDecodeError on non-UTF-8 Windows code pages; unavailable output fails closed instead of raising an AttributeError.

## [0.5.0.10]

### Fixed

- Windows VT-mode enabling now uses the correct Win32 API signatures: `GetStdHandle(STD_OUTPUT_HANDLE)`, `GetConsoleMode(handle, byref(mode))` (BOOL result, mode written through a `DWORD` pointer) and `SetConsoleMode(handle, mode)`; the mode is updated with `ENABLE_PROCESSED_OUTPUT | ENABLE_VIRTUAL_TERMINAL_PROCESSING`, and the original console mode is restored on exit (a restore failure is now reported instead of ignored).

## [0.5.0.9]

### Fixed

- Windows arrow-key selection now follows the `msvcrt` protocol: arrow keys are reported as a `\x00`/`\xe0` prefix followed by `H` (up) or `P` (down); a lone Escape and Ctrl+C cancel immediately; unknown keys are ignored instead of being treated as Escape; keyboard read errors are no longer converted into cancellation.
- Interactive Windows rendering now enables `ENABLE_VIRTUAL_TERMINAL_PROCESSING` via the Win32 API and restores the original console mode; if VT mode cannot be enabled, the text menu is used.
- Terminal setup failures (`termios.tcgetattr()` / `tty.setraw()`) now fall back to the text menu, and the original terminal mode is restored via `finally` on every exit from the interactive loop.

### Changed

- The `numbered` parameter is now passed to the interactive backends; the language menu is displayed without numbers (`en - English (default)` first) in interactive and text modes, while backup menus remain numbered.
- qBittorrent is now checked per platform (psutil, `/proc`, `tasklist`, `pgrep`); if the check cannot be completed, the program reports that the qBittorrent state could not be determined and exits without searching or cleaning the database.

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
