# Longitudinal drift: three observation patterns

LIM's core is domain-neutral. It compares process configuration and observed execution over time. An education tool is one application, not the definition of LIM.

## Observation contract

Compare the same scope, method, field identity and evidence namespace in chronological order. Each capture has a unique ID, a timestamp and a SHA-256 digest of the submitted record. The digest checks record integrity, not the independent existence or trustworthiness of a capture. The collector must establish provenance. An identical configuration may legitimately be captured repeatedly; duplicating a record is not a new independent measurement. Reusing an EAIwork worker run ID makes the relevant execution field unknown. A truncated event history or different task set is not silently compared.

The new engine leaves the original pair and three-observation APIs unchanged. Five observations are the minimum for a final non-stable classification; earlier deviations remain a signal. All classifications describe a finite observed window, not a causal explanation, intent, or indefinite permanence.

| Pattern | Example | Rule |
|---|---|---|
| Structural drift | A A B B B | At least three final readings equal, different from baseline, without an earlier classified progressive/recurrent pattern |
| Progressive drift | A A B C D | At least three transitions, no return to previously observed state |
| Instability | A B A B A | At least three transitions and return to a previous state |
| Temporary | A B B A A | Exactly two transitions, return to baseline |
| Stable | A A A A A | All observed values equal |
| Signal | A A A B B | Changed but insufficient observations for another classification |
| Unknown | A B ? B B | A missing or untrustworthy field, never an alert |

These rules are deliberately categorical: 'progressive' means successive different states, not numerical worsening. Instability is recurrent variation, not necessarily poor performance. A future return may change the classification; a temporary deviation lasting beyond the observation window can look structural. Declared wiring, evidence links and execution preference differ from recorded completed worker identities. An unchanged field does not prove that the entire tool is unchanged. Field-level visibility does not establish AI alignment.

## 100 new label-separated controlled simulations

Observed trace records were produced by the actual EAIwork export at [2d9467552ca3ad32b03cf112ccb1f7cbb7f287e6](https://github.com/E-AI-MODEL/EAIwork-/commit/2d9467552ca3ad32b03cf112ccb1f7cbb7f287e6). The new detector was fixed before composing the new 20 patterns x 5 missions, with unique simulated observation and worker-run IDs. The predictor subprocess only received ordered records, not the scenario names or reference labels. There were 500 generated exports. No workers ran; labels are author-created, not an external blinded trial.

| Reference pattern | Correctly classified |
|---|---:|
| Structural | 30/30 |
| Progressive | 15/15 |
| Instability | 15/15 |
| Temporary | 15/15 |
| Stable | 15/15 |
| Unknown | 5/5 |
| Signal | 5/5 |

| Alert comparison | TP | FN | FP | TN |
|---|---:|---:|---:|---:|
| Previous exact-repeat detector, first 3 observations | 20 | 40 | 10 | 30 |
| Previous exact-repeat detector, baseline + last two | 35 | 25 | 10 | 30 |
| New five-observation rules | 60 | 0 | 0 | 40 |

The previous method does not classify progressive change or instability; first-three vs five also changes the available information. The second comparison uses the same final observation horizon but only three of the available records. The result is a controlled regression on this specific test design, not an estimated accuracy for production, external vendors or unseen configurations. Missing visibility and early signals are separate reference outcomes; treating them as no alarm does not prove absence of drift.

### Reproduce

Use Python 3.12 and Node 24. In a disposable sibling checkout named `work` of EAIwork- at the pinned revision above, copy `research/lim/lim-pairs.ts.txt` to `tests/lim-pairs.ts`; export the earlier baseline trace using the exact commit **b86df0f23a09cda52a2885c0bf32a46b62ffc379**:

```sh
cd ../work
cp research/lim/lim-pairs.ts.txt tests/lim-pairs.ts
git show b86df0f23a09cda52a2885c0bf32a46b62ffc379:packages/operations/src/trace.ts > packages/operations/src/baseline.ts
cd ../lim
python -m unittest
python benchmark_series.py
python external_teachable_machine.py
```

The reproducible generator writes full synthetic inputs and predictions locally, as well as a compact report and reference labels. The raw synthetic inputs are not needed in version control. The SHA-256 receipts and counts are in [series-evidence/result.json](series-evidence/result.json); [labels.json](series-evidence/labels.json) is the separately scored truth table.

## External tool: Google Teachable Machine

On 1 January 2027 the actual [Image Model interface](https://teachablemachine.withgoogle.com/train/image) was used without account, source inspection or supplier cooperation. The Advanced panel exposes epochs, batch size, learning rate, and the footer release label. Five controlled sequences (25 separate UI readbacks) were made in an unsaved project.

| Actual visible epochs | LIM state |
|---|---|
| 50, 60, 70, 80, 90 | Progressive drift |
| 50, 75, 75, 75, 75 | Structural drift |
| 50, 100, 50, 100, 50 | Instability |
| 50, 75, 75, 50, 50 | Temporary |
| 50, 50, 50, 50, 50 | Stable |

Batch size 16, learning rate 0.001 and visible release 2.4.19 # e1ad96 remained equal in all 25 readings. Reload and reopening Advanced showed those same defaults and epochs 50. The [observation record](series-evidence/teachable-machine.json) is transcribed from the rendered accessibility state (no source code or model access); [replay results](series-evidence/teachable-machine-results.json) are generated by the same classifier through the generic panel adapter.

The changes were intentionally made by the researcher; they are neither vendor drift nor evidence of hidden execution changes. No images were uploaded and no model was trained. The exercise demonstrates that LIM can consume observations outside EAIwork without needing code or supplier cooperation. It does not show that visible settings affected training. A displayed release identifier is a label, not a verified software hash.

### Prospective black-box panel

Repeat a clean unauthenticated project workflow in a consistent browser, language, image-model mode and policy window. Record version label, setting defaults, availability of training/export and user action requirements; distinguish interface changes from changes in observed task execution. A separate, predeclared synthetic-image training and prediction probe can measure visible training completion, outputs and latency as distributions, not hidden model identity. Control input, account tier, region, browser and date. Require at least five independent spaced observations, and record missing access as unknown. Do not mix controlled settings changes with vendor baseline measurements. No backend architecture, training dataset, undisclosed prompts, actual internal routing, learning effect, or causal attribution can be established solely from the visible panel.

LIM remains generic; an education-specific policy adapter can later evaluate established changes against an explicit learning design, using EAI Standard where the question calls for that. The core itself makes no such judgment.
