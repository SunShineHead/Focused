# Focused

Focused is a lightweight Python application built around the OASIS project. The current implementation provides a small, installable package and command-line status check, with a foundation for future OASIS capabilities.

> **Integration status:** This repository currently contains a minimal OASIS package scaffold. It does not yet include or claim to implement the full upstream OASIS ontology or platform. Upstream pull requests [#34](https://github.com/dfsantamaria/OASIS/pull/34) and [#37](https://github.com/dfsantamaria/OASIS/pull/37) were reviewed as references for development automation; their changes have not been merged into this repository.

## Current capabilities

- Installable Python package using a `src/` layout.
- `oasis` command-line entry point that reports the application status.
- Unit tests for the status function and CLI output.
- GitHub Actions CI and CodeQL workflows in `.github/workflows/`.
- Dependabot configuration for Python dependencies and GitHub Actions.

> **Project status:** Focused currently contains a small Python package and command-line status check. It is not the upstream OASIS ontology, does not implement OASIS `BehaviorManager`, and does not yet generate agents or behaviors. The references and research material below describe the upstream project and possible future integration; they are not claims of implemented functionality or affiliation.

- Python 3.10 or later
- pip

## Install

From the repository root, install in editable mode:

```bash
python -m pip install -e ".[dev]"
```

For a standard installation without development tools:

```bash
python -m pip install -e ".[dev]"
```

## Run

After installation, run:

```bash
oasis
```

Expected output:

```text
OASIS operational
```

## Offline honeypot event import

The offline importer follows the workflow in [SunShineHead’s honeypot database draft](https://github.com/SunShineHead/awesome-honeypots/commit/8da3762beb64213359561bac387cae0ea9b74208). Use a local JSON Lines file from an authorized lab or a synthetic fixture.

```sh
oasis honeypot import events.jsonl honey.db
oasis honeypot summary honey.db
```

An event needs an ISO 8601 `timestamp` with a UTC offset, a `type` of `connection`, `auth_attempt`, `error`, or `unexpected_error`, and an `ip` address. Optional `source_port` and `attempt_n` fields accept integers. For example:

```json
{"timestamp":"2026-11-28T08:01:12Z","type":"connection","ip":"203.0.113.5","source_port":51432}
```

The import prints JSON counts for inserted, duplicate, and malformed records. Duplicate detection uses the normalized fields saved in the database, so records with the same timestamp, type, IP, source port and attempt number count once. Blank lines are skipped. Invalid records and lines over 64 KiB count as malformed. Only those five metadata fields and a deduplication key are stored. Usernames, passwords, banners, free-form error messages, and raw lines are discarded. The summary reads the database without changing it and prints event counts by IP. Both commands run locally without opening a listener.

## Test and quality checks

Run the test suite with:

```bash
python -m pytest
```

The project also configures Ruff, Black, build, and dependency-audit tools in its development dependencies. When installed, run the checks with:

```bash
ruff check .
black --check .
python -m build
python -m pip_audit
```

GitHub Actions runs CI for changes to `main` and pull requests targeting `main`. CodeQL workflows provide security analysis for Python and GitHub Actions code.

## Project structure

```text
src/oasis/       Python package and CLI
 tests/          Automated tests
 .github/        Dependabot and GitHub Actions configuration
 pyproject.toml  Package metadata and development tooling
```

## Development principles

OASIS-related enhancements should be introduced incrementally and reviewed before merging. Changes should preserve the existing package and test layout, use correctly located workflow and project files, and include tests for new behavior. Security and quality checks must fail visibly when they detect a problem; avoid bypassing failures with unconditional `|| true` commands or enabling automatic merges without adequate validation.

Before adopting upstream OASIS components, verify their compatibility, licensing, provenance, and expected behavior, then document what is integrated and how it is tested.

## Contributing

1. Create a focused branch for the change.
2. Add or update tests alongside behavior changes.
3. Run the tests and relevant quality checks locally.
4. Open a pull request describing the motivation, implementation, and validation performed.
5. Merge only after required checks and review are complete.

## License

No license is currently declared for this repository. Confirm licensing before redistributing this project or incorporating upstream code and assets.
