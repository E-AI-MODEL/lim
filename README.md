<p align="center"><img src="assets/lim-banner.svg" alt="LIM — observable system drift" width="100%"></p>

<p align="center">
  <a href="https://github.com/E-AI-MODEL/lim/actions/workflows/ci.yml"><img src="https://github.com/E-AI-MODEL/lim/actions/workflows/ci.yml/badge.svg" alt="LIM tests"></a>
  <a href="https://github.com/E-AI-MODEL/lim/actions/workflows/lim-collect.yml"><img src="https://github.com/E-AI-MODEL/lim/actions/workflows/lim-collect.yml/badge.svg" alt="Public intake"></a>
  <img src="https://img.shields.io/badge/Python-3.11%2B-286879" alt="Python 3.11+">
  <img src="https://img.shields.io/badge/Core-LLM--free-107c72" alt="LLM-free">
</p>

<p align="center"><a href="#quickstart">Quickstart</a> · <a href="docs/index.md">Documentation</a> · <a href="https://github.com/E-AI-MODEL/lim/tree/data/observations/archive">Public observations</a> · <a href="INGESTION.md">Collection &amp; evidence</a> · <a href="SERIES.md">Drift research</a></p>

## What LIM does

**A feature flag switched from `true` to `false`. What else changed?** LIM compares the fields you select and produces a Markdown report linked to the source records. In this example the logging level and retention period stayed the same. Whether the running service picked up the change remains unknown.

## Quickstart

Try this five-minute example with Python 3.11+ in a fresh virtual environment.

```bash
git clone https://github.com/E-AI-MODEL/lim.git
cd lim
python -m pip install '.[config]'
eai-lim demo
```

The demo captures a synthetic configuration twice in a temporary directory, prints the report and removes its files. No API key, model or project setup is required.

| Field | Baseline | Current | Comparison | Previous | Window pattern |
|---|---|---|---|---|---|
| "declared/feature-enabled" | true | false | "changed" | "changed" | "signal" |
| "declared/logging-level" | "info" | "info" | "unchanged" | "unchanged" | "stable" |
| "declared/retention-days" | 30 | 30 | "unchanged" | "unchanged" | "stable" |

Two captures give a signal. To check persistence, repeat the observation under comparable conditions.

**For your own project**, choose a source, the fields to compare and a baseline. LIM handles the observation IDs and ledger. Search, semantic mappings and research panels are optional.

[Compare releases](#1-github-release) · [Track a configuration](#2-configuration-drift) · [Review audit evidence](docs/REVIEW.md) · [Explore public records](#public-source-pipeline)

## Why LIM exists

LIM helps engineers and auditors answer a review question with records they can check again. Dependabot proposes dependency updates. Terraform compares infrastructure with its desired state. LIM can follow selected declarations across releases and sources, including systems you cannot change. Its comparisons are deterministic and require no LLM.

LIM leaves remediation to the operator. A report cannot certify compliance or establish hidden runtime behavior.

![Evidence chain and analysis architecture](assets/lim-pipeline.svg)

## Observe drift across your project

<p align="center"><img src="assets/lim-drift-signal.svg" alt="LIM measured drift: baseline comparison across seven public Git revisions, per-source change counts and coverage" width="100%"></p>

Real retrospective measurement across seven public LIM revisions: **2 of 12 comparable fields changed (16.7%)**. The revision-ordered line is not a live monitor or a claim of persistent drift. [Open the evidence](project-evidence/multi-public-revisions.json) · [Use this signal in your README](docs/MULTI_SOURCE.md#measured-change-signal).

### Start with your own repository

[Install the CLI](#quickstart) first, then in your existing Git checkout:

```bash
eai-lim project init --detect
# Review the proposed source and field selections first.
eai-lim project init --approve
eai-lim project release --current v1.1.0 --previous v1.0.0
```

LIM detects known local manifests and proposes a config, without automatically admitting sources or reading their contents. One project can compare multiple reviewed sources using one chained ledger. [Multi-source setup and examples](docs/MULTI_SOURCE.md).

## Does the arrangement still support the goal?

A retained change is not necessarily a problem. [Goal alignment](docs/ALIGNMENT.md) evaluates explicit, versioned criteria against verified observations, separately from drift:

- met, unmet or unknown per criterion;
- evidence type and exact LIM2 identity where available;
- improved or regressed criterion relative to the baseline, without rewriting the ledger.

An unmeasured runtime criterion stays unknown rather than turning a configuration check into proof of success.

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

## Public source pipeline

Use the [public archive](https://github.com/E-AI-MODEL/lim/tree/data/observations/archive) to inspect observations from external projects before collecting your own. The first verified archive contains **734 real records**: **686 from external sources** (86 GitHub Action release configurations, 600 npm package-version configurations) and 48 public EAIwork receipts. The archive is separate from application code. The hourly collector processes reviewed sources only; it does not execute remote code or store prompts, raw receipt payloads or personal identifiers.

See the [initial evidence](ingestion-evidence/live-bootstrap.json), [source registry](sources.json), [archive](https://github.com/E-AI-MODEL/lim/tree/data/observations/archive) and [collector runs](https://github.com/E-AI-MODEL/lim/actions/workflows/lim-collect.yml).

Release configurations describe declared state; receipts report events. Neither is by itself proof of observed runtime behavior.

**Beyond software.** The [repeat panel](PANEL.md) connects USGS earthquake revisions, NOAA water-station metadata and US Treasury debt records. Each observation is scoped to the same entity, with repeated daily or hourly capture, checked against the previous comparable record. Real first-run and controlled benchmark evidence are separate. The [public archive](https://github.com/E-AI-MODEL/lim/tree/data/observations/archive) is the authoritative live count.

## How vectorization works

![From a real npm release record to its packed LIM vector](assets/lim-vectorization.svg)

This example uses a real external [npm release observation](https://github.com/E-AI-MODEL/lim/blob/5c49850ddc551a4b92bb0f3b903c54c59f894643/archive/shards/000004-173cfa43d55b98fd.jsonl#L182). Each complete field/value pair receives a categorical dictionary token. The packed vector references that dictionary; original projected values and source receipts remain recoverable. The 20-byte state shown is not the total storage requirement. Token IDs are local to the index; the LIM2 state fingerprint is independent of them.

![Four actual release observations, three exact clusters and their similarity](assets/lim-clusters.svg)

The second figure compares four actual public Action release configurations, captured in the [bootstrap archive](https://github.com/E-AI-MODEL/lim/tree/a02158e76353100529726143c47714a1384c04c2/archive). Two measurements share one exact state; related states are ranked by known-field Jaccard similarity, not by numeric token distance. Different strings such as node16 and nodejs-16 remain different unless an explicitly reviewed mapping makes them equivalent. This is a declared-state example, not measured runtime drift.

[Vector implementation and benchmarks](VECTOR.md) · [Coordinate index](COORDINATES.md) · [Reproduce both illustrations](scripts/render_vector_illustration.py)

## Evidence & performance

| Measurement | Result |
|---|---:|
| Synthetic intake scale | 100,000 records |
| Append throughput | 16,325 records/s |
| Verified SQLite rebuild | 11.596 s |
| Duplicate replay | 100,000 rejected |

[Measured run and full conditions](ingestion-evidence/scale.json). Synthetic throughput is not a count of public observations, nor a cross-hardware performance promise. [Vector benchmark](VECTOR.md) and [coordinate benchmark](COORDINATES.md) distinguish cold index construction from repeated warm queries.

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
