# Contributing to qBittorrent Database Cleaner

Thanks for your interest in contributing. Contributions from human developers
and AI agents are welcome.

## Project overview

- The application is written in Python and requires Python 3.14 or newer.
- Poetry manages project dependencies and the in-project virtual environment.
- Nuitka builds standalone one-file executables.
- Supported release targets are Linux x64, Windows x64 and ARM64, and macOS
  x64 and ARM64.
- The authoritative CI and release implementation is
  `.github/workflows/build.yml`. Consult that file for the exact triggers,
  jobs, platforms, and release steps.

## Shared project principles

- **Original implementation.** The application is implemented from scratch.
  Other software may be studied to understand the domain, but do not copy its
  code or imply that this project is derived from it.
- **English project documentation.** Public project documentation and
  contributor-facing files are maintained in English. This does not restrict
  the languages supported by the application UI.
- **Portability.** Preserve cross-platform behaviour. Consider Windows, Linux,
  and macOS when changing platform-sensitive code.
- **Focused changes.** Prefer the smallest coherent implementation that meets
  the agreed requirements. Preserve existing behaviour unless the change
  explicitly calls for it.
- **Tests.** Behaviour changes and bug fixes should have automated regression
  coverage where practical.

## Authorship and attribution

Author credits should describe substantive contributions and, where useful,
identify the role performed. Keep distinct the project concept and management,
initial architecture or implementation, and substantial later work such as a
major subsystem or redesign. Do not infer authorship from commit metadata alone.

- Identify AI contributors by the actual system or model name and its provider,
  as in the existing README credits: `ChatGPT (OpenAI)` and
  `Flint 1.1 (Recursive)`. Do not present AI systems as human developers.
- Credit only systems or people that made a material contribution. Merely using
  an editor, formatter, test runner, CI service, or other routine tool does not
  make it an author.
- Keep the public author list in `README.md` consistent with the author
  metadata in `pyproject.toml`. Update both when published attribution changes.
- Do not silently remove or rewrite existing credits. Changes to attribution
  should reflect the work actually performed and be agreed with the maintainer.

## Getting started

```sh
git clone <repository-url>
cd qbdbcleaner
poetry install
```

## Contribution workflow

1. Understand the requested change and its acceptance criteria. Use an
   existing issue or pull request when one describes the work; an issue is not
   required when the maintainer has directly assigned the task.
2. Make the change on an appropriate working branch.
3. Add or update tests for the affected behaviour.
4. Run the local checks:

   ```sh
   poetry run python -m py_compile qbdbcleaner.py translations.py test_qbdbcleaner.py
   poetry run python -m unittest -v
   poetry check
   ```

5. Open or update a pull request targeting `master`.
6. Confirm that the required GitHub Actions checks have completed successfully
   on the final pull-request commit. A skipped or cancelled platform job does
   not count as a pass.

The workflow currently runs cross-platform tests and Nuitka smoke builds for
pull requests targeting `master`, pushes to `master`, and version-tag pushes.
It also supports manual dispatch. The workflow file, not this summary, is the
source of truth if the automation changes.

## Changelog policy

`CHANGELOG.md` is the user-facing release history, not a development diary.

- Do not create an `Unreleased` section. Record user-visible changes under
  the version currently stored in `VERSION`.
- The first version heading must match `VERSION` exactly:
  `## [MAJOR.MINOR.REVISION.BUILD]`.
- Use only these category headings, and include a category only when it has
  entries:
  - `Added` — new user-facing functionality.
  - `Changed` — changes to existing user-facing behaviour or interface.
  - `Fixed` — user-visible bug fixes.
  - `Removed` — removed user-facing functionality.
  - `Security` — user-relevant security fixes or changes.
- Write concise entries describing observable changes and their practical
  effect. Use one logical change per bullet.
- Include changes to functionality, behaviour, interface, compatibility,
  installation, or documented usage. Exclude internal refactoring,
  test-only changes, and maintenance work that does not affect users.
- Do not add a bullet merely to say that the version was bumped.
- Preserve previous entries. Never rewrite historical release headings to
  retrofit a later interpretation of the versioning scheme. A heading that
  corresponds to an existing Git tag or release must retain that exact version.
- The release workflow extracts the section matching `VERSION` as the GitHub
  Release notes. Keep the current section complete and suitable for users.

## Versioning

The project uses the four-part format:

`MAJOR.MINOR.REVISION.BUILD`

The `VERSION` file is the authoritative source for the complete application
version.

- **MAJOR** has no fixed upper limit. Increase it for a special major-version
  decision or when `MINOR` would otherwise exceed 99. When it increases,
  reset `MINOR` and `REVISION` to 0.
- **MINOR** ranges from 0 to 99. Increase it when a substantial new capability
  meaningfully changes the application's functionality, or when `REVISION`
  would otherwise exceed 99. Whenever it increases, reset `REVISION` to 0.
- **REVISION** ranges from 0 to 99. For an ordinary application-code change,
  increase it by one together with `BUILD`. It is reset to 0 only when
  `MINOR` or `MAJOR` increases.
- **BUILD** has no fixed upper limit. Increase it by exactly one for every
  separately versioned application-code change. It never resets, including
  when `MINOR` or `MAJOR` increases.

In other words, an ordinary application-code change advances both
`REVISION` and `BUILD`. A deliberate substantial-functionality step advances
`MINOR`, resets `REVISION`, and still advances `BUILD`. When the revision
counter reaches its limit, the next ordinary application-code change advances
`MINOR` automatically. If the minor counter also reaches its limit, the next
required minor advancement increments `MAJOR` and resets the lower components.

Examples:

| Change from | Change type | New version |
|---|---|---|
| `0.6.0.16` | Ordinary fix or improvement | `0.6.1.17` |
| `0.6.1.17` | Another ordinary fix or improvement | `0.6.2.18` |
| `0.6.2.18` | Substantial new functionality | `0.7.0.19` |

The examples illustrate the component rules; use the actual current value in
`VERSION` when calculating the next version.

Changes limited to documentation, tests, or CI configuration do not by
themselves require an application version increment. A CI rerun or another
build of the same source does not increment the version.

### Version consistency

Whenever the application version changes, keep all version references aligned:

- `VERSION` contains the full four-part version.
- `APP_VERSION` in `qbdbcleaner.py` matches `VERSION` exactly.
- `project.version` in `pyproject.toml` matches the first three components.
- The newest `CHANGELOG.md` heading matches `VERSION` exactly.
- The version badge in `README.md` shows the current full version.
- Package filename examples in `README.md` use the literal `<version>`
  placeholder so they do not need updating on every release.
- A release tag uses the form `v<VERSION>`.

The release workflow validates these values before publishing. Do not
retroactively change version numbers associated with existing tags or releases.

## License

By contributing, you agree that your contributions are licensed under
GPL-3.0-or-later.
