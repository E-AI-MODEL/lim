# LIM

**Track what changes in a process, what returns to normal, and what cannot be observed.**

LIM compares timestamped configurations and execution observations deterministically. It works offline on supplied records and does not need a large language model. The core is domain-independent; EAIwork is a first integrated application, not a scope restriction.

- **Structural drift:** a change persists throughout the observed tail.
- **Progressive drift:** successive states keep changing without returning.
- **Instability:** a process repeatedly returns to earlier states.
- **Temporary, signal, stable, unknown:** distinct outcomes, not interchangeable with confirmed drift.

## Run

Python 3.11+ (standard library).

```sh
python -m unittest
python longitudinal.py < captured-traces.jsonl
python observed_panel.py < visible-panels.jsonl
```

Each input line contains one chronologically ordered JSON array. For EAIwork traces, use `longitudinal.capture` to wrap the exact trace with scope, method, observation ID and timestamp. The generic `observed_panel` adapter accepts visible field values with those same boundaries and a canonical SHA-256 receipt; see [external_teachable_machine.py](external_teachable_machine.py). The original pair API `lim.py` and earlier research API `drift.py` remain available.

## Research and evidence

- [Three-pattern detector, 100 label-separated simulated cases and live external UI probe](SERIES.md)
- [Earlier longitudinal experiment](LONGITUDINAL.md)
- [Earlier benchmark](BENCHMARK.md)
- [Initial pilot](PILOT.md)

A result is bounded by the observation method. LIM cannot infer hidden system states, policy compliance, or educational impact solely from changed outputs, and a matching output does not establish an unchanged process.

## LIM vector index

The [vector module](VECTOR.md) stores compact, source-bound process projections and automatically reconnects earlier measurements by a LIM2 code prefix. It groups equal observed states and retrieves similar state clusters without loading full reports.

```sh
python lim_vector.py --db lim.sqlite ingest < captured-traces.jsonl
python lim_vector.py --db lim.sqlite lookup LIM2.<system>.<method>
python lim_vector.py --db lim.sqlite history LIM2.<system>.<method>
python lim_vector.py --db lim.sqlite nearest LIM2.<system>.<method>.<fingerprint>
python lim_vector.py --db lim.sqlite read LIM2.<system>.<method>.<fingerprint>.<measurement>
```

[Measured space and lookup performance](vector-evidence/benchmark.json) uses the same normalized fields in the vector and text baselines. Tool-configuration observations only; no personal identifiers or claims about learning or internal model behavior.

### Repeated coordinate queries (optional)

[CoordinateIndex](COORDINATES.md) builds a bounded in-memory one-hot representation for one comparable series. It preserves the exact original ranking and optionally requires explicit known field equality. Use it for **repeated** queries; cold construction is slower than the existing single-query path. No global domain weights are imposed.

```sh
python coordinate_index.py --db lim.sqlite --series LIM2.<system>.<method> < coordinate-queries.jsonl
```

### Semantic normalization (two independent routes)

[Semantic adapter](SEMANTICS.md) maps reviewed source-contract fields into typed LIM concepts without a language model. It retains declared, observed, and visible-interface categories. The optional local MiniLM encoder proposes matches for unfamiliar terms, never admits an unreviewed mapping. The old vector, history and coordinate APIs remain unchanged.
