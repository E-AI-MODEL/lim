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
