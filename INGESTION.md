# LIM: structured collection, evidence and vector replay

LIM's analysis pipeline now has a standalone LLM-free intake. Every collected record has an explicit data contract, provenance, immutable source revision and SHA-256, canonical projected fields, an independent observation ID and a record digest.

```text
reviewed sources.json
      │
      ▼
bounded read-only collectors / reviewed local JSONL
      │
      ▼
source-specific field projection (no LLM or MiniLM)
      │
      ▼
immutable JSONL shards + chained manifest
      │
      ▼
verified replay into local LIM2 SQLite vector index
      │
      ▼
exact and related-state search, research-specific comparison
```

## Initial live sources

| Source | Evidence |
|---|---|
| Official checkout, setup-node, setup-python and upload-artifact release tags | Pinned public action metadata: declared runtime and file entry point only (reviewed legacy publish and checkout runner plugins mapped to runner-plugin, entry point unknown) |
| Six npm packages: lodash, express, axios, three, ajv and prettier | Declared package metadata: stable version, dependency specifications, engines and install-script presence; no tarball or code download |
| EAIwork public factory receipt branch | Claimed worker invocation metadata: task kind, worker, version, origin, receipt result, source/contract/attestation digests, timestamp |

The source register specifies per-source limits. GitHub API queries and raw file GETs are explicit, bounded, and sequential; no arbitrary host discovery, action execution, web probing, raw prompt or receipt-input storage, or secret transport to third parties. Public release metadata is not observed runtime. A factory receipt establishes what the published receipt reports, not a proof of correctness or independent runtime validation. Observed collection time and original reported event time are distinct fields. A tag sampled historically is not a longitudinal runtime observation.

Four public action sources can backfill up to two pages of tags, up to 12 new pinned manifests per source per round. Each round selects up to 24 previously uncollected EAIwork receipts (newest first; older missing records are not ignored). Six npm sources each select up to 100 previously uncollected stable version configurations from one abbreviated packument GET. The declared tarball SHA-1 identifies a source revision, not a Git commit; the packument SHA-256 binds the retrieved document. Changes to normalized metadata for a version create a distinct observation. Unchanged document keys are skipped. The collector does not attempt immediate retries; a source stops on access/rate limits or repeated transport errors. Overall maximum is 100 requests, 2 MB per response, no external model/API inference. Unexpected, unsupported or inaccessible content does not become an observation. Collection reports distinguish skipped records and failures.

The generic `local_semantic` adapter accepts any explicitly reviewed semantic contract already supported by LIM; it does not depend on GitHub Actions or on education. A concrete example is [sources-local.example.json](sources-local.example.json). Operator must explicitly verify that the source is public/non-personal, permitted and appropriate for the contracted mapping. Arbitrary unknown content, fields or personal data must not be sent to a public archive. Add a new deterministic adapter and reviewed source entry for new domains. No unrestricted crawl or automatically approved sources.

## Cross-domain repeat panels

The [public panel adapters](PANEL.md) add three bounded source families. Date/hour capture buckets distinguish re-observation from duplicate documents; entity-scoped comparison distinguishes a changed published field from ordinary cross-entity variation. Only three additional requests at most per round.

## Where the records live

The dedicated data branch `data/observations` carries only incremental archive data changes; the code remains on main. Each immutable JSONL shard contains up to 250 records, addressed by content hash. The append-only manifest links entries to the preceding hash. The archive uses a disposable SQLite key index to ensure that identical source documents cannot be counted twice, conflicting identities fail closed, and no record is published until the new batch is validated. The workflow publishes a new data-branch tree in a normal non-force Git push; concurrent changes stop publication rather than overwrite history.

A fresh vector DB is rebuilt from the verified archive, checked for SQLite integrity and exact record count, and only then moved to the target location. The cache/index is derived, not authoritative, and not committed to Git. Incomplete source inputs and raw source byte digests are retained as provenance (not source contents). The public repository is not an unlimited data lake. A reviewed stop threshold of 250,000 records or 250 MB uncompressed shard storage prevents uncontrolled repository growth; large retained collections should use separately reviewed, content-addressed storage with a manifest in Git. See [GitHub repository limits](https://docs.github.com/en/repositories/creating-and-managing-repositories/repository-limits). The 100k scale test below is local synthetic data, not public archive content.

## Run locally

```sh
python -m unittest
python ingestion.py --archive ./archive collect
python ingestion.py --archive ./archive verify
python ingestion.py --archive ./archive rebuild --db ./fresh-lim.sqlite
```

For a reviewed local semantic source, use the separate explicit registry and JSONL envelopes with source revision (40 hex), locator, optional source version/time, entity and payload. The raw payload is not stored:

```sh
python ingestion.py --registry sources-local.example.json --archive ./local-archive ingest-jsonl --source my-public-structured-source < source-envelopes.jsonl
```

The example is not enabled in the scheduled workflow. Data collection stores only projected fields. The generic index API can search compatible scopes/methods, but cross-source equivalence and specifically temporal drift still need a valid comparison contract. Do not run mission history against historical tag snapshots in retrieval order, or infer current process drift from source versions alone.

## Autonomous operation

The workflow `.github/workflows/lim-collect.yml` runs on the repository's main branch with an hourly schedule at minute 17 and a manual dispatch option. It checks out the precise code revision and the dedicated data branch; runs tests; collects, verifies and rebuilds the vector DB; commits only new immutable shards and the updated manifest; and reports partial coverage transparently. No model or subscription is required. A standard runner in a public repo is free under [GitHub's Actions usage policy](https://docs.github.com/en/actions/concepts/billing-and-usage). GitHub scheduling may be delayed; there is no promise of exact minute delivery. Scheduled source additions remain bounded by the registry.

## Scale and real bootstrap evidence

The published bootstrap is a verified 734-record archive: 86 external GitHub Action configurations, 600 external npm package configurations and 48 EAIwork receipts, collected in 152 successful requests across three accepted rounds; an additional six-request replay added zero records. Three shards and their chained manifest were verified; replay into SQLite recovered all 734 records. See [bootstrap evidence](ingestion-evidence/live-bootstrap.json).

The independent synthetic test exercised 100,000 locally generated records in 400 shards: append 6.125 s, verification 1.870 s, index rebuild 11.596 s, and duplicate replay 7.638 s with all 100,000 duplicates rejected. Archive 65,884,580 bytes; index 42,520,576 bytes. These figures are local and hardware-dependent; no synthetic records were published. See [raw benchmark](ingestion-evidence/scale.json).

| Measurement | Result |
|---|---:|
| Synthetic intake scale | 100,000 records |
| Append throughput | 16,325 records/s |
| Verified SQLite rebuild | 11.596 s |
| Duplicate replay | 100,000 rejected |

Synthetic throughput is not a count of public observations, nor a cross-hardware performance promise.
