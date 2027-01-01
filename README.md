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

The badge **Δ 2/12** counts changed fields in this historical comparison. [View the full chart](assets/lim-drift-signal.svg).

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

From the root of a Git checkout with supported manifests and a full tag history, run `eai-lim project init --detect`. Open `lim.proposed.json` and review the sources and fields. After review, use two reachable tags from your project in chronological order.

```bash
eai-lim project init --approve
eai-lim project release --previous v1.0.0 --current v1.1.0
cat .lim/report/report.md
```

Keep the ledger and reports private. Multi-source reports also generate a [compact README badge and a detailed chart](docs/MULTI_SOURCE.md#measured-change-signal). Review aggregate data before publishing it.

## Goal alignment

A change can improve one criterion and leave another unresolved. A [versioned goal contract](docs/ALIGNMENT.md) specifies the expected value and the kind of evidence each criterion requires. LIM reports `met`, `not_met` or `unknown`. A missing runtime observation cannot satisfy a runtime criterion.

**External pilot.** One observer changed and restored a setting in Teachable Machine, Google Translate and Bing Translator. The blinded scorer recognized all six visible transitions. It also accepted all three deliberately incorrect intermediate values because it only checked for a change and a return. The new [route check](docs/EXTERNAL_CONTROLS.md#verify-the-intended-route) compares each action and expected state. It caught all three substitutions on replay. [Protocol, evidence gaps and replay instructions](docs/EXTERNAL_CONTROLS.md).

## Observation quality

Use `eai-lim observe` to check a delivered event stream against a receipt kept at capture. LIM separates movements from confirmed selections and reports unknown when evidence is incomplete. In the [0.5 field trial](research/field050/), the raw slider false alarm disappeared, but three of nine routes remained unresolved. Events lost before the first receipt can still cause false alarms and missed detours.

**Cross-check observations (0.6).** `eai-lim crosscheck contract.json policy.json channels.json` compares a separately captured action sequence and reviewed display observations. In the [independent repeat](research/field060-independent/), the engine classified all nine observed routes correctly. When one display lost a step, a complete agreeing witness corrected all six derived errors, with no abstentions. When all channels lost the same event, three false alarms and three missed detours remained. Missing or contradictory witnesses can give `unknown`. A policy names the capture paths; it does not prove that they are independent or that hidden actions occurred.

[Input contract and executable example](research/field060-independent/README.md#example).

## Public evidence

| Collection | What you can inspect |
|---|---|
| [Observation archive](https://github.com/E-AI-MODEL/lim/tree/data/observations/archive) | The [initial collection](ingestion-evidence/live-bootstrap.json) includes 86 GitHub Action configurations, 600 npm package versions and 48 EAIwork receipts. |
| [Public data series](PANEL.md) | Repeated observations of USGS earthquake records, NOAA station metadata and US Treasury data. |
| [Collection method](INGESTION.md) | [Reviewed sources](sources.json), provenance checks and [collector runs](https://github.com/E-AI-MODEL/lim/actions/workflows/lim-collect.yml). |

## How vectorization works

[![From an npm release to its LIM vector](assets/lim-vectorization.svg)](assets/lim-vectorization.svg)

This example uses a real external [npm release observation](https://github.com/E-AI-MODEL/lim/blob/5c49850ddc551a4b92bb0f3b903c54c59f894643/archive/shards/000004-173cfa43d55b98fd.jsonl#L182). Each complete field/value pair receives a categorical dictionary token. The packed vector references that dictionary; original projected values and source receipts remain recoverable. The 20-byte state shown is not the total storage requirement. Token IDs are local to the index; the LIM2 state fingerprint is independent of them.

## Comparing release configurations

[![Four releases and three distinct states](assets/lim-clusters.svg)](assets/lim-clusters.svg)

The second figure compares four actual public Action release configurations, captured in the [bootstrap archive](https://github.com/E-AI-MODEL/lim/tree/a02158e76353100529726143c47714a1384c04c2/archive). Two measurements share one exact state; related states are ranked by known-field Jaccard similarity, not by numeric token distance. Different strings such as node16 and nodejs-16 remain different unless an explicitly reviewed mapping makes them equivalent. This is a declared-state example, not measured runtime drift.

[Vector implementation and benchmarks](VECTOR.md) · [Coordinate index](COORDINATES.md) · [Reproduce both illustrations](scripts/render_vector_illustration.py)

## Guides and reference

- [Compare several sources](docs/MULTI_SOURCE.md) · [Review audit evidence](docs/REVIEW.md) · [Review proposed mappings](docs/EXTERNAL_CONTROLS.md#review-a-mapping)
- [Architecture](docs/architecture.md) · [Evidence chain](assets/lim-pipeline.svg) · [Roadmap](docs/ROADMAP.md)
- [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)

<details>
<summary>Worked examples for releases, configuration and audit</summary>

## Project examples

Run all three synthetic examples from the LIM checkout after installation:

```bash
bash examples/run-quickstarts.sh
```

That runs three explicitly synthetic local demonstrations, printing paths to working JSON and Markdown reports.

### 1. GitHub release

In an existing Git checkout with `package.json`, use your own reachable release tags:

```bash
eai-lim project init --template github-release
eai-lim project release --current v1.1.0 --previous v1.0.0
cat .lim/report/report.md
```

Or [copy the release Action workflow](.github/examples/lim-on-release.yml). Full Git history and tags are required.

### 2. Configuration drift

```bash
eai-lim project init --template configuration --directory my-config
cd my-config
eai-lim project capture
printf '%s\n' '{"features":{"enabled":false},"logging":{"level":"info"},"retentionDays":30}' >settings.json
eai-lim project capture
eai-lim project report
cat .lim/report/report.md
```

### 3. Audit evidence

```bash
eai-lim project init --template audit --directory audit-demo
cd audit-demo
eai-lim project capture
eai-lim project report
cat .lim/report/report.md
```

Compare explicit expectations with selected declared controls; no certification of actual control enforcement. The report includes the source digest, configuration fingerprint and LIM2 observation identity; the vector index is rebuilt in memory from the single project ledger. Two comparable captures signal changes, not confirmed structural drift.

### Configure without Python

```yaml
schema: lim-project-v1
project: my-app
source:
  adapter: file
  path: settings.json
registry: registry.json
frequency: daily
baseline:
  mode: first_capture
```

The [project guide](docs/PROJECT.md) covers shareable typed registries, five reference adapters (local, Git, npm, PyPI, OCI descriptor), optional explicit aliases, private evidence storage, verification, release workflow and cadence. No arbitrary host or executable adapter is accepted. Frequency describes intended cadence; an external scheduler is required for periodic capture, or use the provided release Action.

</details>

<details>
<summary>Performance measurements</summary>

## Evidence & performance

| Measurement | Result |
|---|---:|
| Synthetic intake scale | 100,000 records |
| Append throughput | 16,325 records/s |
| Verified SQLite rebuild | 11.596 s |
| Duplicate replay | 100,000 rejected |

[Measured run and full conditions](ingestion-evidence/scale.json). Synthetic throughput is not a count of public observations, nor a cross-hardware performance promise. [Vector benchmark](VECTOR.md) and [coordinate benchmark](COORDINATES.md) distinguish cold index construction from repeated warm queries.

</details>

<details>
<summary>Repository map and research references</summary>

## Repository map

| Path | Purpose |
|---|---|
| `eai_lim/` | Public Python interface, templates and CLI |
| `project_*.py`, `registries/` | Declarative project adapters, evidence and reporting |
| `ingestion.py`, `sources.json` | Intake, archive, source contracts |
| `lim_vector.py`, `coordinate_index.py` | Storage and retrieval |
| `semantic_registry.py`, `semantic_adapter.py` | Deterministic field mapping |
| `minilm_suggest.py` | Optional local encoder, proposals only |
| `longitudinal.py`, `drift.py` | Time-series comparison |
| `tests/`, `test_*.py` | Integration and historical regression tests |
| `*-evidence/`, `benchmark_*.py` | Research artifacts and reproducible experiments |
| `docs/`, `assets/` | Documentation and architecture visuals |
| `data/observations` branch | Immutable public observation archive |

Published research entry points and paths are preserved for reproducibility. The public package adds a consistent interface without changing those algorithms.

## Read the research

[Drift classification](SERIES.md) · [Earlier longitudinal experiment](LONGITUDINAL.md) · [Vector IDs and retrieval](VECTOR.md) · [Multidimensional indexing](COORDINATES.md) · [Semantic mapping](SEMANTICS.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Product roadmap](docs/ROADMAP.md)

LIM's results are scoped to observations and their collection method. Identical outputs cannot establish identical hidden processes. New semantic mappings need review; the optional encoder never changes authoritative fields on its own.

</details>
