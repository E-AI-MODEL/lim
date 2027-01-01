# Observe one project across its manifests

LIM 0.3 adds a second configuration contract. Existing LIM 0.2 projects keep their original ledger and identifiers; no migration is performed implicitly.

## Set up a project

In an existing Git checkout, install LIM from a reviewed release, then:

```bash
eai-lim project init --detect
# Inspect lim.proposed.json. Remove sources or fields you do not want.
eai-lim project init --approve
eai-lim project release --current v1.1.0 --previous v1.0.0
```

The detection step only lists known local filenames. It does not read their contents, query a host, approve a source, run a capture or overwrite existing config. `--detect --local` proposes file-based manifest sources for manual observations rather than Git releases. Explicitly approve the proposed configuration before capture. The default `.lim/observations.jsonl` is the only durable observation ledger; the vector index is rebuilt in memory. Keep the ledger private unless all selected fields are approved for publication.

Use `project capture` and `project report` instead of `project release` for repeated observations. Select cadence in the configuration, and schedule that command separately if needed. The release shortcut deliberately creates a fresh two-revision ledger; automatic recurrence is not a property of the file itself.

## Configuration and contracts

```yaml
schema: lim-project-v2
project: my-service
frequency: release
sources:
  - id: application
    source:
      adapter: git-manifest
      path: package.json
      format: npm
    registry:
      schema: lim-field-registry-v1
      version: npm-selected-v1
      adapter: git-manifest
      fields:
        - id: dependencies
          path: [dependencies]
          type: string_map
          layer: declared
```

Every source has an explicit, unique ID, adapter, versioned registry and optional baseline. The entire effective contract (including adapter versions) is hashed. Any change to that contract requires a new comparison series, not a silent reinterpretation of past records. Each batch binds all Git-backed sources to one exact revision, resolving file paths relative to the configuration directory (including nested projects); external or local captures have individual acquisition timestamps and source digests. Source failures are recorded as unavailable, without fabricated hashes or vector IDs. A Git source whose path is not in the commit tree is recorded as absent, see [added and removed files](#added-and-removed-files). Each successfully captured source keeps its own LIM2 identity and field mapping in the same chained batch ledger. Verification replays those records using the unchanged vector engine.

The original file, Git JSON/YAML, npm, PyPI, and OCI descriptor adapters are supported. Two new built-in adapters, Git manifest and local manifest, use conservative, reviewed projections:

| Profile | Fields selected by default |
|---|---|
| npm / package.json | Node range, dependency maps, package version |
| Python / pyproject.toml | PEP 621 Python range, dependency declarations, build requirements, package version |
| Rust / Cargo.toml | Edition, Rust version, dependency names, package version |
| Go / go.mod | Module, Go version, toolchain, require count |
| Dockerfile | Literal base images, stage count, explicit final user |
| GitHub Actions / .github/workflows | Event names, job IDs, runner labels, action references |

No repo code or Docker instructions are executed. Go and Docker projections handle only the documented simple syntax; unsupported syntax returns unavailable instead of guessing. Unspecified fields remain unknown. Inherited Cargo workspace values, dynamic Python metadata, resolved dependency trees, arbitrary Docker build expressions and actual workflow execution are not claimed. GitHub workflow projection uses true/false booleans without mistaking the YAML key `on` for a boolean; original v1 YAML behavior remains version-compatible.

## Added and removed files

A commit tree can prove that a file did not exist in that revision. LIM keeps this separate from a file that it could not read.

| State in the report | Meaning |
|---|---|
| File added / File removed | The reviewed source exists in only one of the first and latest revisions. Its fields are listed, but do not count as comparable. |
| File not in these versions | The reviewed source exists in none of the compared revisions. Detection reads the current checkout, so newer files appear here. |
| Incomplete data | The file exists, but at least one selected field has no value, or the file could not be read. The report lists these fields under "Not established". |

Each Git batch also stores the names of the known manifest and workflow files in that commit. The report uses them to show files that were added or removed outside the reviewed sources. Their contents are not read. If a name cannot be recorded, or a link replaces the workflow folder, the report says that the list is incomplete.

A local file that is missing stays unavailable, because there is no commit tree to prove why. An explicit expectation for an absent file stays unknown. Ledgers from LIM 0.5 and earlier stay valid, without the file list. LIM 0.5.0 and earlier cannot read a ledger that contains these new records. LIM 0.6.0 cannot read one that lists a filename with a space. [Changelog](../CHANGELOG.md).

A map with a credential-shaped key such as `db_password` is still withheld as a whole. The exception is a value that can only be a version range, so a package named `pbkdf2-password` no longer hides the other dependencies.

## Measured change signal

![Measured change signal](../assets/lim-drift-signal.svg)

This is a retrospective **real measurement** on seven exact public LIM revisions between v0.1.0 and v0.2.0. It is not a live health indicator. See [the revision-bound aggregate evidence](../project-evidence/multi-public-revisions.json).

The primary line plots `changed / comparable baseline fields` per batch; it is not a learned score, geometric distance of hash digits or probability. Per-source bars show the same ratio with explicit counts and coverage; observed changes use neutral blue, not red fault or risk styling. Missing/partial observations are shown as open points, hatching or gaps, never filled in as zero change. Source strip sparklines show changes hidden by the aggregate.

- Baseline is fixed to the first batch or explicitly declared expectations; missing baseline fields are never backfilled.
- Two comparable captures can establish a change signal, not persistent structural drift. Structural/progressive drift requires the longitudinal classifier's five-reading rule; repeated identical Git revisions cannot inflate it. Git histories must advance to descendants; revisits or branch comparisons require separate ledgers.
- Unknown coverage or interrupted cadence takes precedence over a green status. A rendered asset is a timestamped snapshot, not an always-current status. Periodic data beyond its intended cadence is marked stale **at generation**.
- The private Markdown report identifies the changed selected fields and their values; public graphics retain aggregate counts only. A report's JSON names exact source evidence and LIM2 observation IDs. An SVG is only a derived aggregate representation; no field values are included in it.

### Add the compact badge to your README

Multi-source reports include an 18 px high `badge.svg` and a separate detailed `signal.svg`. Copy the reviewed badge from `.lim/report/` to `assets/lim-badge.svg` and link to an approved report or release. Keep the ledger and private reports out of Git.

[![LIM change snapshot](../assets/lim-badge.svg)](../assets/lim-drift-signal.svg)

```markdown
[![LIM change snapshot](assets/lim-badge.svg)](https://github.com/OWNER/REPO/releases)
```

Replace the link target with your public evidence URL. The badge (Δ) shows changed fields divided by comparable fields at capture time. Baseline, incomplete and stale states replace the count when applicable.

For automatic updates, adapt the [release workflow](../.github/examples/lim-signal-on-release.yml). Create a separate `lim-signal` branch, pin a reviewed LIM commit with badge support and set `LIM_PUBLISH_SIGNAL=true`. This example publishes only `badge.svg` at `https://raw.githubusercontent.com/OWNER/REPO/lim-signal/badge.svg`. Old charts on that branch will no longer refresh. Release comparisons cover two revisions.

## Optional goal contract

[Evaluate alignment independently of drift](ALIGNMENT.md). A goal contract can be evaluated against the current verified ledger using `project report --goals lim-goals.yaml`; it does not change observation identifiers, sources or history.

## Limits

Up to 32 sources, 64 selected fields each; each raw source at most 2 MB; effective config 128 KB; a batch at most 2 MB; single ledger at most 10,000 batches / 100 MB. Existing archive updates are verified and atomically replaced; at larger sizes this write cost should be benchmarked before changing the storage design. The existing public research collector is independent of this user-project interface; the collector's hard limit is 100 requests per run, not a limit on local project file reads.

The SDK remains a reviewed static protocol. New community manifest projections or adapters require clear input contracts, bounded acquisition, source identity, exact evidence, and regression fixtures; arbitrary executable plugin imports remain out of scope.
