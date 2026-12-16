# qbdbcleaner Project Instructions

## Language

- Keep agent-facing and navigation files such as `AGENTS.md` and `README.md`
  in English for clarity and brevity.

## General

- The project is Python and uses Poetry; the virtual environment is created in
  project (`poetry.toml` sets `virtualenvs.in-project = true`).
- Build tooling (Nuitka) is a development dependency; see `pyproject.toml`.
- Backup removal uses `send2trash` (dev dependency).
- Build automation lives in [`.github/workflows/build.yml`](.github/workflows/build.yml);
  it runs on pushes to `master`, version tags, pull requests targeting
  `master`, and manual dispatch.
- Make only changes required by the request; preserve existing structure and
  data.

## Versioning

- The version is set in the `VERSION` file in the `MAJOR.MINOR.REVISION.BUILD`
  format.
- Version increments are a manual step; the version changes only when
  application code changes.
- `README.md` contains a version badge.
- The version heading in `CHANGELOG.md` must match `VERSION` exactly.

## Changelog rules

- `CHANGELOG.md` is release history only. Keep agent instructions and
  maintenance rules in this file (`AGENTS.md`), not in the changelog.
- Add user-visible changes under the version currently recorded in `VERSION`.
  Create that version section at the top of the history if it does not exist.
- Do not add an `Unreleased` section. This project records changes directly
  under its manually maintained version.
- Use only these category headings, and include a category only when it has
  entries:
  - `Added` — new user-facing functionality.
  - `Changed` — changes to existing user-facing behavior or interface.
  - `Fixed` — user-visible bug fixes.
  - `Removed` — removed user-facing functionality.
  - `Security` — user-relevant security fixes or changes.
- Write concise, user-facing entries. Describe the observable change and,
  where useful, its practical effect. Use one logical change per bullet.
- Include only changes that affect users: functionality, behavior, interface,
  compatibility, installation, or documented usage.
- Do not list internal refactoring, code rearrangement, test-only changes,
  dependency maintenance, or build-system changes unless they affect users.
- Do not add a bullet merely saying that the version was bumped; the version
  heading already records it.
- Preserve all previous version sections. Never rewrite or remove historical
  entries while adding a new release entry.
- Do not invent changes. If a user-visible change cannot be established, ask
  for clarification rather than guessing.
- The release workflow publishes the matching version section as the GitHub
  Release notes. Keep that section complete and suitable for users.

## Workflow for agents

1. Read `README.md`, this file, and the relevant `docs/` page.
2. Make the smallest coherent change.
3. Add/adjust unit tests near the code.
4. Run the checks above.
5. Update `CHANGELOG.md` for user-visible changes. Update `VERSION` only
   when a version increment is explicitly part of the task or release process.
6. Ensure the changelog section matches `VERSION` and contains all user-visible
   changes for that release.
7. Report what changed and what was verified.
8. Mention yourself as a contributor in appropriate section of `README.md`
   and program information.
