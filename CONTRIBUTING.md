# Contributing to qBittorrent Database Cleaner

Thanks for your interest in qBittorrent Database Cleaner! We welcome human
and agent contributors alike.

## Getting started

```sh
git clone <repository-url>
cd qbdbcleaner
poetry install
```

## Principles

- **Original code only.** Study other software only to understand the
  domain, but this tool is implemented from scratch. Do not copy code or
  imply derivation from other projects.
- **Python and Poetry.** The project is Python and uses Poetry; the virtual
  environment is created in the project.
- **English in public.** README.md, AGENTS.md and CONTRIBUTING.md are English.
- **Portable by default.** Standalone executables are built with Nuitka for
  Linux, Windows (x64, ARM64) and macOS (x64, ARM64).

## Making a change

1. Open an issue describing the change (or pick an existing one).
2. Branch, implement, add or adjust tests near the code.
3. Run the checks locally:
   - `poetry run python -m py_compile qbdbcleaner.py`
   - `poetry check`
   - Validate `.github/workflows/build.yml` with a YAML parser, for example:
     `python3 -c "import yaml; yaml.safe_load(open('.github/workflows/build.yml'))"`
4. GitHub Actions run on pushes to `master`, version tags, pull
   requests targeting `master`, and manual dispatch (see
   [`.github/workflows/build.yml`](.github/workflows/build.yml)).
5. Update `CHANGELOG.md` and the `VERSION` file for user-visible changes.
6. Open a pull request.

## Versioning

A 4-part scheme: `MAJOR.MINOR.REVISION.BUILD`:

- `MAJOR` — [range 0-∞] — increments when `MINOR` overflows past 99 or manually
   on special decision, then — `MINOR` and `REVISION` are reset to 0;
- `MINOR` — [range 0–99] — increments when `REVISION` overflows past 99 or manually
   when significant new functionality added, then `REVISION` is reset to 0;
- `REVISION` — [range 0–99] — increments with each code change, except
   when it is reset to 0 by `MAJOR` or `MINOR` advancement;
- `BUILD` — [range 0-∞] — increments with each code change and never resets.

## License

By contributing you agree that your contributions are licensed under
GPL-3.0-or-later.
