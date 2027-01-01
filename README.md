<p align="center"><img src="assets/lim-mini.svg" alt="LIM · Observable system drift" width="100%"></p>

<p align="center">
  <a href="https://github.com/E-AI-MODEL/lim/actions/workflows/ci.yml"><img src="https://github.com/E-AI-MODEL/lim/actions/workflows/ci.yml/badge.svg" alt="LIM tests"></a>
  <a href="https://github.com/E-AI-MODEL/lim/actions/workflows/lim-collect.yml"><img src="https://github.com/E-AI-MODEL/lim/actions/workflows/lim-collect.yml/badge.svg" alt="Public intake"></a>
  <a href="docs/MULTI_SOURCE.md#measured-change-signal"><img src="assets/lim-badge.svg" alt="LIM snapshot across seven revisions: 2 of 12 fields changed" height="18"></a>
  <img src="https://img.shields.io/badge/Python-3.11%2B-286879" alt="Python 3.11+">
  <img src="https://img.shields.io/badge/Core-LLM--free-107c72" alt="LLM-free">
</p>

**Compare what changed across releases and check whether the evidence supports a stated goal.**

LIM is a Python CLI for engineers and reviewers. Select fields from configuration files, release manifests or observation records. LIM compares them against a baseline and links each finding to its source. The comparison runs locally without a language model.

[Quickstart](#quickstart) · [Project guide](docs/PROJECT.md) · [Goal criteria](docs/ALIGNMENT.md) · [Public evidence](#public-evidence) · [Documentation](docs/index.md)

[![How LIM turns source records into comparable observations](assets/lim-pipeline.svg)](docs/architecture.md)

## A release review in three questions

| Question | Finding | Evidence |
|---|---|---|
| What changed? | In the seventh revision of LIM, 2 of 12 comparable fields differed from the first revision. | [Seven Git revisions](project-evidence/multi-public-revisions.json) |
| Where? | One Python package field and one CI field changed. The four collection workflow fields stayed the same. | [Review the timeline](docs/REVIEW.md) |
| Did the change persist? | Unknown. The series ends at the first observed difference. | [How LIM classifies drift](SERIES.md) |

The badge **Δ 2/12** counts changed fields in this historical comparison. The seven revisions span one hour of development, so this shows how a report reads, not long-term drift. [View the full chart](assets/lim-drift-signal.svg).

## Quickstart

Use Python 3.11+ in a fresh virtual environment. Install from the current checkout for the demo and mapping review commands.

```bash
git clone https://github.com/E-AI-MODEL/lim.git
cd lim
python -m pip install '.[config]'
eai-lim demo
```

The demo changes a synthetic feature flag, prints a Markdown report and removes its temporary files. Here is an excerpt.

| Field | Baseline | Current | Comparison | Previous | Window pattern |
|---|---|---|---|---|---|
| "declared/feature-enabled" | true | false | "changed" | "changed" | "signal" |
| "declared/logging-level" | "info" | "info" | "unchanged" | "unchanged" | "stable" |
| "declared/retention-days" | 30 | 30 | "unchanged" | "unchanged" | "stable" |

The flag changed in a file. Verifying that a running service used the new setting requires an execution record.

## Start with your own repository

From the root of a Git checkout with supported manifests and a full tag history, run `eai-lim project init --detect`. Open `lim.proposed.json` and review the sources and fields. After review, replace the example tags with two tags from your project, oldest first.

```bash
eai-lim project init --approve
eai-lim project release --previous v1.0.0 --current v1.1.0
cat .lim/report/report.md
```

The report lists changed fields and any known manifest or workflow file that was added or removed between the two tags. To run the comparison again, pass a new ledger path with `--ledger`.

Keep the ledger and reports private. Multi-source reports also generate a [compact README badge and a detailed chart](docs/MULTI_SOURCE.md#measured-change-signal). Review aggregate data before publishing it.

## Goals and unknowns

A change can improve one criterion and leave another unresolved. A [goal contract](docs/ALIGNMENT.md) names the expected value and the kind of evidence that each criterion needs. LIM reports `met`, `not_met` or `unknown`. A configuration file cannot satisfy a criterion that needs a runtime observation.

LIM also has experimental checks for steps recorded by hand in a user interface. The [field trials](docs/FIELD_TRIALS.md) show what they caught and what they missed.

## Public evidence

| Collection | What you can inspect |
|---|---|
| [Observation archive](https://github.com/E-AI-MODEL/lim/tree/data/observations/archive) | The [initial collection](ingestion-evidence/live-bootstrap.json) includes 86 GitHub Action configurations, 600 npm package versions and 48 EAIwork receipts. |
| [Public data series](PANEL.md) | Repeated observations of USGS earthquake records, NOAA station metadata and US Treasury data. |
| [Collection method](INGESTION.md) | [Reviewed sources](sources.json), provenance checks and [collector runs](https://github.com/E-AI-MODEL/lim/actions/workflows/lim-collect.yml). |

## Guides and reference

- **Use it:** [Project guide](docs/PROJECT.md) · [Several sources](docs/MULTI_SOURCE.md) · [Worked reviews](docs/REVIEW.md) · [GitHub Action](.github/examples/lim-on-release.yml)
- **Understand it:** [Architecture and repository map](docs/architecture.md) · [Vector index](VECTOR.md) · [Drift classes](SERIES.md) · [All documentation](docs/index.md)
- **Take part:** [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Roadmap](docs/ROADMAP.md) · [Changelog](CHANGELOG.md)

LIM's results cover the selected observations and how they were collected. They do not prove what a running system does.

## License

LIM is available under the [Apache License 2.0](LICENSE). Records from third parties in the observation archive and evidence folders remain subject to their publishers' terms.
