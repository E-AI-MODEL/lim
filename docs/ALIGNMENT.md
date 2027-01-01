# Goal alignment: evaluate the intended arrangement

Drift answers what changed. A goal contract answers whether explicitly selected evidence meets the chosen criteria. A change can improve the fit, worsen it or leave it unchanged. No model interprets a goal or guesses whether an observed change is good.

## Run on your existing project

LIM 0.3.1 adds goal contracts to the v2 multi-source project interface. They do not change the observation contract, ledger, source hashes or LIM2 IDs.

```bash
# Review the goal contract, then evaluate the existing verified ledger:
eai-lim project report --goals lim-goals.yaml
eai-lim project verify --goals lim-goals.yaml
# Or evaluate a release comparison:
eai-lim project release --current v1.1.0 --previous v1.0.0 --goals lim-goals.yaml
```

The optional composite Action input `goals` is a relative path, resolved inside the same project directory as the configuration. Reports include a separate alignment result and immutable goal contract fingerprint. The rendered overview shows required-criteria coverage separately from measured drift. Both the JSON and the private Markdown report contain evidence-linked criterion evaluations.

## Define the goal and testable criteria

```yaml
schema: lim-goals-v1
id: local-build-goal
version: "1"
title: Keep the required build validation in the project.
criteria:
  - id: build-check
    label: Product-engine validation is declared.
    source: validation-workflow
    field: declared/job-ids
    value_type: string_set
    operator: contains_all
    expected: [product-engine]
    required: true
    evidence_kind: declared_version_configuration
```

The title is explanatory text and is never executed or interpreted. Each criterion names the exact source, field, typed predicate, expected value, required/advisory designation and necessary evidence kind. Evidence-kind mismatch, unknown source or field, unobserved values, unavailable latest capture and stale periodic measurements remain unknown. Unknown sources/fields are permitted as **explicit evidence gaps**, not automatically treated as available.

| Operator | Applicable value type |
|---|---|
| equals, not_equals | any approved field type |
| at_least, at_most | integer, number |
| contains_all, contains_none | string_set |
| contains_keys, excludes_keys | string_map; expected list of keys |
| map_contains | string_map; expected key/value map |

The evaluator reports met, not_met or unknown per criterion, with the exact source observation and LIM2 identity when available. It compares each criterion with its baseline evaluation and returns improved, regressed, unchanged or unknown, independent of the raw drift distance. An unavailable latest observation is not substituted with an older one.

At least one criterion must be designated required. An explicit unmet required criterion takes precedence; otherwise, any required unknown prevents the aggregate from being assessed. All required criteria met is reported as `criteria_met`, **not** a certificate that the overall goal is achieved. Advisory criteria remain visible but cannot satisfy or defeat required criteria. A periodic report generated after its cadence marks overall current alignment unknown, while retaining the historical snapshot result.

The title and values are not a request for the tool to act. There is no arbitrary script, expression evaluator, embedding, weighted alignment probability or automatically approved goal. A new reviewed goal/version produces a different fingerprint while the same observation ledger remains intact.

## A real project example

[Example Fruitscan criteria](../examples/lim-goals.yaml) distinguish declared reference coverage and presence of validation from observed standalone and concurrent-camera regression results. The latter require evidence from actual test runs, not manifest declarations. Without an approved runtime evidence source the two runtime criteria correctly remain unknown.

Execution/runtime criteria also require an exact subject-build identity, surface, protocol and comparator identity. The same source observation must carry matching typed fields. An older build or different surface, protocol or comparator remains unknown, even when the metric is identical. The reserved expected value `$batch_revision` binds to the measured Git revision rather than an unrelated checked-out HEAD; for non-Git subjects use an exact 40- or 64-hex identity.

For any domain, define your own testable criteria and permitted sources. Do not equate agreement with a baseline with goal alignment, or an observed configuration change with harm.
