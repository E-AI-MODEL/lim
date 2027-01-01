# LIM vector index

The original LIM concept combined a lookup code with compact numerical and semantic representations. LIM2 retains partial recognition and introduces a deterministic process-specific vector, without the obsolete reversible character shift. It is not a language-model embedding. Exact matching and approximate (similarity-ranked) matching are separate.

## 1. Identity, fingerprint, measurement

```text
LIM2.<system>.<method>.<observed-state fingerprint>.<measurement>
     └ stable ┘ └stable┘ └ cluster: same observed fields ┘ └ one capture ┘
```

Each dot-separated segment has an explicit purpose:

| Segment | Meaning |
|---|---|
| System | Stable scope of one tool or mission; 128-bit SHA-256-derived identifier |
| Method | Versioned comparison method; 128-bit SHA-256-derived identifier |
| Fingerprint | Full SHA-256 of canonical projected fields, not source text or output prose |
| Measurement | 128-bit SHA-256-derived ID from scope, method and unique capture ID |
 
A complete leading segment prefix retrieves the corresponding records, for instance system + method retrieves the whole comparison history. System + method + fingerprint finds every observation of the same projected state. Full measurement code loads exactly one observation. Arbitrary truncated hex prefixes are rejected to prevent ambiguous matches. No need to know a past score, whole file name or code suffix. A repeated capture ID is idempotent for identical content, rejected on conflict, and cannot overwrite a prior observation.

This scheme uses hashes for identity and integrity, not anonymity, encryption, or authentication. Only non-personal, explicitly selected tool and process metadata is in scope. Hashes of low-entropy identifiers are not privacy protection. A hash cannot prove who collected the observation or whether a source is truthful; the collector remains responsible for source provenance and independent observations.

## 2. Compact vectors and exact clusters

The existing EAIwork adapter supplies the plan/task features, declared input wiring, evidence-link identities, declared execution preference and observed completed worker identity. References to task and worker IDs are not substitutes for the content of those tasks or workers. The raw trace is not retained by this local index, only the normalized fields and the source SHA-256. A trace with truncated events fails before indexing.

Each unique (field, canonical JSON value) is assigned a dictionary token. A state vector is the packed sequence of 32-bit tokens; its exact cluster is the fingerprint of the original field map, independently of dictionary allocation. Dictionary, vector, postings, source receipts and time-ordered observations are all in a single SQLite database. Repeated states do not duplicate the vector. The vector can be reconstructed without ambiguity. A complete retrieval verifies both state and observation digests. Source evidence should be maintained by the source owner; this index cannot recover omitted information or recreate the original report wording.

Similar clusters are ranked using exact Jaccard similarity over known (field, value) tokens:

```
similarity = shared_known / (known_in_query + known_in_candidate - shared_known)
```

Unknown values do not create shared positive matches; the returned result includes known and total field counts for both vectors. Similarity of 1 can still mean only a matching observed subset, not full coverage. Results are restricted to the same system and method. Zero-overlap states are not suggested. For a bounded series (up to 4,096 exact clusters), the packed vectors are scanned; larger series use the inverted token index. Both compute the same ranking, with deterministic tie breaking. Neighbourhoods are query-relative; LIM does not force overlapping similar states into one transitive cluster. The exact fingerprint always remains the stable state identifier.

## 3. Longitudinal retrieval and future self-alignment

Ingest one or many trace envelopes, then use a system + method prefix to automatically retrieve the chronological observations. LIM compares the recovered vectors with the existing longitudinal classifier. Missing data, changed task sets, duplicate timestamps and reused completed-worker run IDs retain their conservative handling. Every observation carries a separate source hash and receipt; history rejects corrupted state or receipt. The optional explicit expectation map is stored separately from observed state, so later alignment can compare an authorized baseline with actual declared and observed execution.

A declared configuration is not proof of actual execution, and a similar configuration is not proof of alignment. The current module returns alignment unknown; an explicit self-alignment test with expectations and measurement-version controls is a future task. No educational judgment is embedded in the vector index.

## 4. Use

```sh
python -m unittest
python lim_vector.py --db /tmp/lim.sqlite ingest < series-evidence/inputs.jsonl
python lim_vector.py --db /tmp/lim.sqlite lookup LIM2.<system>.<method>
python lim_vector.py --db /tmp/lim.sqlite history LIM2.<system>.<method>
python lim_vector.py --db /tmp/lim.sqlite nearest LIM2.<system>.<method>.<fingerprint>
python lim_vector.py --db /tmp/lim.sqlite read LIM2.<system>.<method>.<fingerprint>.<measurement>
```

The example input is generated by the reproducible benchmark in [SERIES.md](SERIES.md), rather than real individuals' traces. `ingest` emits the resulting codes; copy the relevant leading segments. Use `lookup` with `--limit` to bound the output; the Python API supports chronological pagination via the last returned cursor. Use a disposable database for trials. Store access controls, retention and backup are deployment responsibilities.

## 5. Benchmark

Reproduce from the current LIM repository and the pinned EAIwork checkout (see [SERIES.md](SERIES.md)):

```sh
python benchmark_series.py
python benchmark_vector.py
```

The measured workloads are 500 synthetic process exports produced by the actual EAIwork exporter (100 simulated missions, 235 distinct exact states) and a larger synthetic scaling test (10,000 observations, one series with 1,000 exact states repeated ten times). The latter uses controlled variations derived from a normalized exporter projection; it is not 10,000 live runs. The benchmark stores the **same normalized information** in readable reports, compact JSONL, a deduplicated/indexed SQLite text store, and the LIM vector database. Exact full read verifies both hashes for all baselines. Similarity uses the identical known-field score and ranking. For partial lookup, every method returns the same ordered list of measurement codes; the vector API additionally returns metadata. File scans operate on compact JSONL, a more favorable text baseline than searching human prose.

### Final implementation measurements

Decimal MB; all database sizes include dictionaries, state/observation storage and indexes. Gzip is an archival comparison, not an indexed lookup database.

| Measurements | Readable text | Compact JSONL | Indexed text DB | Vector DB | Reduction vs readable text | Reduction vs indexed text DB |
|---:|---:|---:|---:|---:|---:|---:|
| 500 | 1.01 MB | 0.98 MB | 1.45 MB | 0.55 MB | 45.1% | 61.8% |
| 10,000 | 20.27 MB | 19.75 MB | 17.58 MB | 4.88 MB | 75.9% | 72.3% |

| Workload | Query | Text file scan | Indexed text | LIM vector |
|---|---|---:|---:|---:|
| 500 | Exact full read | 0.322 ms | 0.033 ms | 0.090 ms |
| 500 | Partial cluster ID | 0.542 ms | 0.005 ms | 0.023 ms |
| 500 | Top 10 related clusters | — | 0.218 ms | 0.043 ms |
| 10,000 | Exact full read | 9.303 ms | 0.035 ms | 0.106 ms |
| 10,000 | Partial cluster ID | 12.284 ms | 0.011 ms | 0.060 ms |
| 10,000 | Top 10 related clusters | — | 73.493 ms | 2.717 ms |

At 10,000 records the vector index uses **75.9% less storage** than the same readable reports and 72.3% less than the deduplicated indexed text database. Exact full retrieval is 87.6× faster than a text-file scan, and partial cluster lookup is 205.8× faster. Related-cluster ranking is 27.1× faster than scanning the indexed text states in the same scope. The indexed-text database is still faster for exact/partial lookup, a deliberate and important comparison. Gzipped text is smaller on disk than the queryable vector index (2.00 MB versus 4.88 MB at 10,000); compression alone does not provide equivalent random access or cluster ranking. The unprojected 500 trace JSONL records occupy 2.18 MB; the vector database is not a lossless replacement for the raw trace.

All 100 sampled exact reads, 80 partial cluster lookups and 80 top-10 rankings across the two datasets matched the text control. All 100 recovered EAIwork histories matched the previous longitudinal detector field for field. 22 unit tests passed and the actual CLI ingest, lookup, read, nearest and history entrypoints were exercised. Medians use 150 exact reads, 120 partial lookups and 120 similarity queries for each workload. p95 and byte counts are in [benchmark.json](vector-evidence/benchmark.json).

These are **local warm-cache timings** (Python 3.12.16, SQLite 3.55.0, x86_64), on controlled simulated data. They are not a guarantee of internet latency, production speed, or accuracy. The large workload intentionally includes repeated states and one scope; a different proportion of unique states, larger values or sparse feature distributions changes both space and speed. The indexed-text baseline is a sensible existing alternative, and disk storage and actual retrieval should be measured again on a new representative workload.

The [pre-index measurement](vector-evidence/benchmark-pre-index.json) used the same two datasets but had a slower partial-cluster lookup at scale. Adding an exact state lookup and (state, timestamp, row ID) index reduced that cost, using somewhat more disk. Earlier implementation timing is retained, not averaged into the final result.

Final module SHA-256: `15272f0cadacdd10db218e80856b338aa8271fa0b7b9feb3e1183380d4b63299`. Benchmark script SHA-256: `e38a6d8b15f3985dc2a111cfe4d1ae16c55a7707400109dfaa82fb86da944118`.

## Illustrations

### From a release to a vector

[![From an npm release to its LIM vector](assets/lim-vectorization.svg)](assets/lim-vectorization.svg)

This example uses a real external [npm release observation](https://github.com/E-AI-MODEL/lim/blob/5c49850ddc551a4b92bb0f3b903c54c59f894643/archive/shards/000004-173cfa43d55b98fd.jsonl#L182). Each complete field/value pair receives a categorical dictionary token. The packed vector references that dictionary; original projected values and source receipts remain recoverable. The 20-byte state shown is not the total storage requirement. Token IDs are local to the index; the LIM2 state fingerprint is independent of them.

### Four releases, three states

[![Four releases and three distinct states](assets/lim-clusters.svg)](assets/lim-clusters.svg)

This figure compares four actual public Action release configurations, captured in the [bootstrap archive](https://github.com/E-AI-MODEL/lim/tree/a02158e76353100529726143c47714a1384c04c2/archive). Two measurements share one exact state; related states are ranked by known-field Jaccard similarity, not by numeric token distance. Different strings such as node16 and nodejs-16 remain different unless an explicitly reviewed mapping makes them equivalent. This is a declared-state example, not measured runtime drift.

[Coordinate index](COORDINATES.md) · [Reproduce both illustrations](scripts/render_vector_illustration.py)
