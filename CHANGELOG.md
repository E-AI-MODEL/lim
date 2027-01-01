# Changelog

LIM is alpha software. Until 1.0, a minor version can contain breaking changes. They are always listed first.

## 0.7.0 (2027-01-01)

### Breaking

- **`eai-lim project verify` now fails when there is nothing to verify.** A missing or empty ledger gives exit code 2. In 0.6.0 and earlier it gave exit code 0, so a mistyped `--ledger` path looked like a successful check.
  - **Who is affected:** scripts and workflows that run `project verify` before the first capture.
  - **What to do:** run `project capture` or `project release` first, or skip `verify` until the ledger exists. Do not ignore exit code 2, because it also reports a damaged ledger.
- **LIM 0.6.0 and earlier cannot read some new ledgers.** This applies to projects with a space in the name of a manifest or workflow file. Ledgers from earlier versions stay valid in 0.7.0.

### Fixed

- A workflow file with a space in its name, such as `Code scan.yml`, no longer stops `project init --detect` for the whole project.
- Other unsupported filenames are skipped with a message. The release report then says that its file list is incomplete.

### Changed

- A command without `lim.yaml` names the two setup commands.
- A locked ledger explains the lock and when it can be removed. LIM never removes it by itself.

## 0.6.0 (2027-01-01)

Includes versions 0.3.1, 0.4.0, 0.5.0 and 0.5.1, which were not released separately.

### Breaking

- LIM 0.5.1 introduced records for absent files and file lists. Versions before 0.5.1 cannot read ledgers that contain them. Earlier ledgers stay valid.

### Added

- Release reports list added and removed manifest and workflow files, and name fields without a value.
- `eai-lim crosscheck`, `observe`, `route` and `review` are experimental checks. [Field trials and limits](docs/FIELD_TRIALS.md).
- `eai-lim demo` prints a working report in one command.
- Goal contracts check selected evidence against explicit criteria.
- Apache License 2.0.

### Fixed

- A package name such as `pbkdf2-password` no longer hides the other dependencies.

## 0.3.0 (2027-01-01)

- Projects with several sources, manifest detection and a measured change signal.

## 0.2.0 (2027-01-01)

- Declarative project configuration, reports, five adapters and the release Action.

## 0.1.0 (2027-01-01)

- First public release: collector, observation archive and vector index.
