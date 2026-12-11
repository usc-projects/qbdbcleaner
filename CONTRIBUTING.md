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

- **Original code only.** Study other qBittorrent clients to understand the
  domain, but this tool is implemented from scratch. Do not copy code or
  imply derivation from other projects.
- **Python and Poetry.** The project is Python and uses Poetry; the virtual
  environment is created in the project.
- **English in public.** README, AGENTS.md and CONTRIBUTING are English.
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
4. GitHub Actions are manual to conserve the monthly minutes budget:
   the build workflow runs only on manual dispatch (see
   [`.github/workflows/build.yml`](.github/workflows/build.yml)).
5. Update `CHANGELOG.md` and the `VERSION` file for user-visible changes
   (see Versioning in `AGENTS.md`).
6. Open a pull request.

## Versioning

The version is set in the `VERSION` file in the
`MAJOR.MINOR.REVISION.BUILD` format; increments are a manual step; the
version changes only when application code changes; `README.md` contains
a version badge.

## License

By contributing you agree that your contributions are licensed under
GPL-3.0-or-later.
