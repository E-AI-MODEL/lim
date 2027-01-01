# LIM product decisions

## 0.6: compare several recordings

`eai-lim crosscheck` compares an action log with separate display readings. It is experimental and does not change the release comparison. [Results and limits](FIELD_TRIALS.md). No further interface checks are planned before the test with independent users.

## 0.5.1: file changes in release reports

Reports show files that were added or removed between two revisions, and keep them separate from files that could not be read. [States and compatibility](MULTI_SOURCE.md#added-and-removed-files). LIM is licensed under Apache 2.0. Both are first available in the v0.6.0 release, because 0.5.1 was not released separately.

## 0.3.1: readable change and goal criteria

Measured changes use neutral, mobile-readable reporting. Explicit goal contracts are evaluated separately from drift, preserving source-specific evidence, unknowns and the one durable ledger.

## 0.3: repo-wide projects

See [multi-source projects](MULTI_SOURCE.md): versioned batch ledger; known-manifest discovery and reviewed ecosystem profiles; local measured drift signal, evidence and opt-in release publication. The 0.2 decisions below describe the preserved v1 interface. Large-project scaling, independent usability and community integrations remain open tests.

## 0.2: first-use workflow

The goal is a first usable report within ten minutes, rather than a larger collection of algorithms.

| Feedback | Disposition | Acceptance |
|---|---|---|
| Positioning | Implemented | First screen explains audience, difference from update/reconciliation tools and limits. |
| Three use cases | Implemented | Git release, configuration and explicit control expectations produce JSON and Markdown. |
| Declarative configuration | Implemented | Typed source/registry/baseline/cadence; no Python authoring or generated execution. |
| Adapter ecosystem | Implemented starter SDK | Five static adapters including PyPI, npm and OCI descriptor. Arbitrary crawl, live authenticated registry access and unreviewed dynamic plugins not included. |
| Release integration | Implemented | Composite action + workflow example; CI executes real two-tag fixture. No remediations or uploads by default. |
| Vector meaning | Explicit | Categorical tokens and known-field Jaccard; value aliases require explicit review. |
| Semantic registry | Implemented | Canonical versioned registry artifact; shareable per-adapter field registries. |
| Scaling | Verified fallback | 4,100-state boundary test and exact required-field ranking. Sharding only after evidence of need. |
| Hosted usage | Roadmap | Existing GitHub Actions for user-owned repositories, private artifact/data storage with clear access and retention; no new paid service. |

## Next, not promises

1. Test first-use with independent users, including one non-developer. Measure elapsed time to first report, setup failures and actual usability.
2. Collect enough real cross-domain repeat panels to measure sensitivity and false positives using independently reviewed change labels. Do not equate public metadata revision with execution or scientific anomaly.
3. Review community adapters with a source-bound contract, scoped permissions and tests. A managed registry connector or structured public endpoint can be proposed, not enabled by default.
4. Evaluate authenticated storage/API access only once actual demand and deployment constraints are known. The default stays local, LLM-free and reviewable. If a hosted option is added, access isolation and retention must precede public deployment.
5. Train or fine-tune the optional semantic candidate encoder only on reviewed labels with frozen held-out sources, compare against explicit deterministic mapping, and retain human admission. No model is necessary for the core.

No adoption, compliance, production-readiness or state-of-the-art performance claim follows merely from passing software tests.
