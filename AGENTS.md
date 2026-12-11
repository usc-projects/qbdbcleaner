# qbdbcleaner Project Instructions

## Language

- Keep agent-facing and navigation files such as `AGENTS.md` and `README.md`
  in English for clarity and brevity.

## General

- The project is Python and uses Poetry; the virtual environment is created in
  project (`poetry.toml` sets `virtualenvs.in-project = true`).
- Build tooling (Nuitka) is a development dependency; see `pyproject.toml`.
- Build automation lives in [`.github/workflows/build.yml`](.github/workflows/build.yml)
  (manual dispatch only).
- Make only changes required by the request; preserve existing structure and
  data.
