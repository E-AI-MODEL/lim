# Coordinate index: exact geometry, explicit relevance

The IDs in LIM's token dictionary are categorical labels, not numerical distances. Each known field/value pair defines a one-hot axis. A state is a point in the resulting space. More shared axes mean higher Jaccard similarity, regardless of the integer assigned to a token. Unknowns create no positive match.

The optional coordinate index represents each point as an integer bit mask, built from the existing vectors and dictionary for one system and method. Shared axes are counted by bitwise intersection and population count. This gives exactly the existing known-feature Jaccard score, with the same deterministic top-k tie-breaking. No full-text scan, new persistent index, schema change, or change to the primary LIM-ID. A cache built for a stale database state fails explicitly, including changes by another SQLite connection. Bounds are 4,096 states and 16,384 tokens per series; larger series use the exact packed-vector fallback in the public CLI. Required fields are applied before ranking, not dropped. Direct cache API still raises IndexUnavailable. The [4,100-state boundary benchmark](project-evidence/fallback.json) checks both constrained and unconstrained parity; fallback timing is machine-dependent and not the warm-cache speed. No sharding is necessary for this bound; separate source/method scopes remain independent.

## When relevance is explicit

Generic distance alone cannot establish what is meaningful. A source-wiring comparison may require the same declared input source; a version comparison may require the same worker identity. The optional `required_fields` list means exactly what it says: only candidates with known, exactly matching values on those axes qualify. The remaining known features still determine the Jaccard ranking. A missing required query field returns an explicit unknown; missing candidate values cannot satisfy the requirement. A query cluster automatically qualifies if it has all required values; clients can exclude that cluster when looking for other states. No fixed importance weights, semantic claims, inferred alignment or assumed educational goals.

## Measured result

Reproduce the 500 exporter projections and 10,000 synthetic scaling observations using [SERIES.md](SERIES.md), then run:

```sh
python -m unittest
python benchmark_series.py
python benchmark_coordinates.py
```

[Raw benchmark](coordinate-evidence/benchmark.json) describes timings in milliseconds. There were 100 randomly selected distinct state queries in each workload: all 200 exact top-10 rankings were identical to the existing LIM2 nearest function. The cache and original ranking used the same candidate set and known-feature score.

| Workload | Existing median | Warm coordinates | Cold build + query | Warm speedup |
|---|---:|---:|---:|---:|
| 500 exporter projections, 235 states | 0.047 ms | 0.014 ms | 0.101 ms | 3.3× |
| 10,000 synthetic records, 1,000 states | 2.646 ms | 0.238 ms | 4.410 ms | 11.1× |

The first cold query is slower. The sampled one-series cache at 1,000 states retained about 297 KB of shallow Python structures. The SQLite database size stayed exactly the same (4,878,336 bytes for the larger data set). This is an optional cache for repeated queries, not a mandatory default or a claim of faster first lookup. Local warm-cache timings are hardware dependent.

A second controlled test generated 100 new query cases, each with 24 candidates and one specified required field. It includes 20 easy, 20 hard, 20 mixed, 20 missing-query-field and 20 no-qualifying-counterpart cases. Labels were assigned from the stated comparison requirement before prediction. The result is a test of observable retrieval constraints, not independent human judgment of semantic relevance.

| Cases | Neutral Jaccard top-five qualified | Explicit required-field top-five qualified |
|---|---:|---:|
| Easy | 95/100 | 100/100 |
| Hard | 0/100 | 100/100 |
| Mixed | 26/100 | 100/100 |
| Query field missing | 0; 100 unknown candidates | No suggestions; explicit unknown |
| No matching counterpart | 0; 84 known mismatches, 16 unknown | No qualifying counterpart |

The conditioned search returned 300/300 relevant results for the 60 answerable controlled queries (neutral: 121/300); the 40 other queries had no unjustified suggestions after excluding the query state itself. All 100 queries also matched the explicit reference filter on top of the original exhaustive Jaccard ranking. Conditioned warm median 0.016 ms versus reference filter 0.094 ms; cold including index construction 0.210 ms. The candidate selection and labels were authored for this test and are reproducible, not independent externally validated results. Neutral Jaccard remains the general default, and no new weights were adopted.

## Use

The existing single-query `lim_vector.py nearest` command works unchanged. For multiple queries in one comparable series:

```sh
python coordinate_index.py --db lim.sqlite --series LIM2.<system>.<method> < queries.jsonl
```

Input lines have `cluster`, optional `required_fields`, `min_similarity` and `limit`:

```json
{"cluster":"LIM2.<system>.<method>.<fingerprint>","required_fields":["source/target"],"limit":10}
```

Python users can create `CoordinateIndex(store, series_prefix)` and repeatedly call `search`; rebuild after changes. Treat the ID and exact similarity as observable lookup results, not claims about hidden workflow state, relevance without a stated criterion, or alignment. This module does not change observation persistence, longitudinal classification, the prior code, or any consumer repository.
