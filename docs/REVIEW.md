# Reviewing a change with LIM

Start with a question that a record can answer. Keep the revision, selected fields, baseline and report together. Keep the original ledger private if it contains sensitive configuration.

## Did a release change the project?

[Seven public revisions of LIM](../project-evidence/multi-public-revisions.json) were captured retrospectively. Each source contributed four comparable fields in the final batch.

| Source | Changes from baseline in batches 1 through 7 |
|---|---|
| Python package | 0, 0, 0, 0, 0, 0, 1 |
| CI workflow | 0, 0, 0, 0, 0, 0, 1 |
| Collection workflow | 0, 0, 0, 0, 0, 0, 0 |

The final batch differs on 2 of 12 fields. A reviewer can locate the two affected sources and inspect their revisions. The record ends at the change. Persistence is still open. [Compare your own releases](../README.md#1-github-release).

## Does the declared control match the expectation?

Run the [audit example](../README.md#3-audit-evidence). This excerpt comes from the synthetic controls template.

| Field | Baseline | Current | Comparison | Previous | Window pattern |
|---|---|---|---|---|---|
| "declared/external-sharing" | false | false | "unchanged" | "unknown" | "unknown" |

Here the baseline is an explicit expectation. One observation can match it even though there is no previous capture. To establish enforcement, obtain independent evidence of what happens during a sharing attempt. Keep that criterion unknown until measured. [Define goal criteria](ALIGNMENT.md).

## What should I keep?

- Record the question, source, field definitions and baseline before interpreting a change.
- Check the source revision, digest, configuration fingerprint and gaps. Verify the ledger following the [project guide](PROJECT.md).
- Report the observation separately from its effect. A matching digest does not establish that the source was truthful.
- For an external comparison, inspect the [public archive](https://github.com/E-AI-MODEL/lim/tree/data/observations/archive) and its [collection rules](../INGESTION.md). Check which records are comparable before counting changes.

The CLI handles identities and storage. Vector search, semantic suggestions and research panels are optional. Review any proposed field equivalence before using it across sources.
