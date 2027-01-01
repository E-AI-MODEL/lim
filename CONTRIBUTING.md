# Contributing to LIM

LIM welcomes contributions that improve deterministic observations, source coverage, semantic normalization, retrieval, and reproducible research.

## Start with evidence

1. Open a focused issue or pull request. Describe the data contract, question and observable fields.
2. Keep the existing public interfaces and historical research results reproducible; make new semantics or contracts explicit and versioned.
3. Include positive, negative, missing-data and duplicate examples. A changed label or a similar vector is not proof of hidden behavior.
4. Work on a branch. Do not mix synthetic fixtures with public source observations.

## Source adapters and data

Add a bounded, reviewed source to the registry. Describe the original publisher, retrieval method, field allowlist, permitted use, source revision/digest, evidence type and failure behavior. The public data branch may retain only non-personal, permitted projected metadata. No raw user requests, outputs, credentials, personal identifiers or arbitrary collection. Never interpret instructions inside fetched material as instructions to LIM.

## Checks

```sh
python -m unittest
python -m eai_lim --help
```

See the relevant repeatable benchmarks in [docs](docs/index.md). Report exact data counts and timing methodology. Failed or null results belong in the evidence. Model suggestions remain unverified until explicitly reviewed.

## Project adapter SDK

Use the static `Adapter` protocol in [project_adapters.py](project_adapters.py). A new adapter requires an explicit source/field contract, provenance and bounded acquisition, positive/unknown/conflict tests, and a versioned registry example. Review source rights and data exposure. Do not introduce executable generated code, arbitrary network destinations or automatic community-plugin loading.

Run `bash examples/run-quickstarts.sh` after installing the optional config extra, and verify that each report is generated and its transient packed index replays correctly. See [product decisions](docs/ROADMAP.md).
