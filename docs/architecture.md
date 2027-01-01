# Architecture and interfaces

![LIM evidence flow](../assets/lim-pipeline.svg)

| Layer | Implementation |
|---|---|
| Source contracts and collection | `sources.json`, `ingestion.py` |
| Typed, source-scoped semantics | `semantic_registry.py`, `semantic_adapter.py` |
| Local encoder suggestions (optional) | `minilm_suggest.py` |
| Immutable record/shard verification | `ingestion.Archive` |
| LIM-ID, packed state vectors and retrieval | `lim_vector.py` |
| Optional repeated-query coordinate cache | `coordinate_index.py` |
| Longitudinal comparison | `longitudinal.py`, earlier `drift.py` |
| Stable public package and command | `eai_lim/`, `pyproject.toml` |

The repository deliberately retains the original research module entrypoints and evidence paths, so older measured experiments can be reproduced without breakage. The public facade consolidates the supported toolkit without moving or changing verified algorithms. New integration tests belong in `tests/`. Historical benchmark scripts and their evidence directories are separately reproducible.

The data branch is append-only. An observation hash authenticates integrity relative to known bytes, not the truth of a claim. A projected vector is lossy relative to raw source contents. A source receipt states what is observed. A versioned semantic adapter states what a field means. A comparison policy states what may be compared. None of these layers assert alignment until an independently defined expectation is available and the actual evidence supports it.

An optional MiniLM candidate generator and the coordinate cache have no authority over the source registry, evidence or workflow. They are explicitly selected, not silently enabled.

## User-owned projects

The [project interface](PROJECT.md) is deliberately separate from the public collector. `lim.yaml` selects one static adapter and a versioned field registry; the project ledger binds capture identity, source SHA-256 and exact configuration. A report replays the ledger into the existing LIM2 core and exports JSON and Markdown using a transient verified packed vector index. The release Action reads committed structured data, without executing the observed repository. No project observation is sent into the shared public archive.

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
