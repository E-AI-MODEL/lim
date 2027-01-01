<p align="center"><img src="assets/lim-banner.svg" alt="LIM — observable system drift" width="100%"></p>

<p align="center">
  <a href="https://github.com/E-AI-MODEL/lim/actions/workflows/ci.yml"><img src="https://github.com/E-AI-MODEL/lim/actions/workflows/ci.yml/badge.svg" alt="LIM tests"></a>
  <a href="https://github.com/E-AI-MODEL/lim/actions/workflows/lim-collect.yml"><img src="https://github.com/E-AI-MODEL/lim/actions/workflows/lim-collect.yml/badge.svg" alt="Public intake"></a>
  <img src="https://img.shields.io/badge/Python-3.11%2B-286879" alt="Python 3.11+">
  <img src="https://img.shields.io/badge/Core-LLM--free-107c72" alt="LLM-free">
</p>

<p align="center"><a href="#quickstart">Quickstart</a> · <a href="docs/index.md">Documentation</a> · <a href="https://github.com/E-AI-MODEL/lim/tree/data/observations/archive">Public observations</a> · <a href="INGESTION.md">Collection &amp; evidence</a> · <a href="SERIES.md">Drift research</a></p>

## What LIM does

LIM records how a system is configured or observed, makes comparable states searchable, and distinguishes persistent change from temporary variation. It is domain-independent. No language model is required for ingestion, indexing or comparison.

Use it to establish a reproducible history across software versions, workflow receipts, visible system states or other explicitly defined observation contracts.

![Evidence chain and analysis architecture](assets/lim-pipeline.svg)

| Capability | Implementation |
|---|---|
| Collect | Bounded public source adapters; source-bound typed records |
| Preserve | Content-addressed JSONL shards and chained manifest |
| Retrieve | LIM2 identifiers, exact history, similar state clusters |
| Compare | Structural drift, progressive drift, instability and unknown states |
| Extend | Explicit semantic registry; optional local encoder for mapping suggestions |

## Public source pipeline

The first verified archive contains **734 real records**: **686 from external sources** (86 GitHub Action release configurations, 600 npm package-version configurations) and 48 public EAIwork receipts. The archive is separate from application code. The hourly collector processes reviewed sources only; it does not execute remote code or store prompts, raw receipt payloads or personal identifiers.

See the [initial evidence](ingestion-evidence/live-bootstrap.json), [source registry](sources.json), [archive](https://github.com/E-AI-MODEL/lim/tree/data/observations/archive) and [collector runs](https://github.com/E-AI-MODEL/lim/actions/workflows/lim-collect.yml).

Release configurations describe declared state; receipts report events. Neither is by itself proof of observed runtime behavior.

**Beyond software.** The [repeat panel](PANEL.md) connects USGS earthquake revisions, NOAA water-station metadata and US Treasury debt records. Each observation is scoped to the same entity, with repeated daily or hourly capture, checked against the previous comparable record. Real first-run and controlled benchmark evidence are separate. The [public archive](https://github.com/E-AI-MODEL/lim/tree/data/observations/archive) is the authoritative live count.

## Quickstart

Python 3.11 or later. Core dependencies: standard library.

```bash
git clone https://github.com/E-AI-MODEL/lim.git
cd lim
python -m pip install .
eai-lim --help
python -m unittest
```

Rebuild a local searchable index from the public archive:

```bash
git clone --branch data/observations --single-branch https://github.com/E-AI-MODEL/lim.git ../lim-data
eai-lim ingest --archive ../lim-data/archive verify
eai-lim ingest --archive ../lim-data/archive rebuild --db lim.sqlite
eai-lim vector --db lim.sqlite --help
```

Collect into an independent local archive:

```bash
eai-lim ingest --archive ./local-archive collect
```

A reviewed local enclosure can be ingested with the [local source contract](sources-local.example.json). Read [Ingestion](INGESTION.md) before introducing sources.

## How vectorization works

![From a real npm release record to its packed LIM vector](assets/lim-vectorization.svg)

This example uses a real external [npm release observation](https://github.com/E-AI-MODEL/lim/blob/5c49850ddc551a4b92bb0f3b903c54c59f894643/archive/shards/000004-173cfa43d55b98fd.jsonl#L182). Each complete field/value pair receives a categorical dictionary token. The packed vector references that dictionary; original projected values and source receipts remain recoverable. The 20-byte state shown is not the total storage requirement. Token IDs are local to the index; the LIM2 state fingerprint is independent of them.

![Four actual release observations, three exact clusters and their similarity](assets/lim-clusters.svg)

The second figure compares four actual public Action release configurations, captured in the [bootstrap archive](https://github.com/E-AI-MODEL/lim/tree/a02158e76353100529726143c47714a1384c04c2/archive). Two measurements share one exact state; related states are ranked by known-field Jaccard similarity, not by numeric token distance. This is a declared-state example, not measured runtime drift.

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
| `eai_lim/` | Public Python interface and CLI |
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

[Drift classification](SERIES.md) · [Earlier longitudinal experiment](LONGITUDINAL.md) · [Vector IDs and retrieval](VECTOR.md) · [Multidimensional indexing](COORDINATES.md) · [Semantic mapping](SEMANTICS.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)

LIM's results are scoped to observations and their collection method. Identical outputs cannot establish identical hidden processes. New semantic mappings need review; the optional encoder never changes authoritative fields on its own.
