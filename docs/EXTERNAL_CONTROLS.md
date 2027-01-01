# What can a reviewer establish from a public interface?

On 2027-01-01 one observer operated three public interfaces in a desktop browser.
No account, provider integration, source code, network inspection, training data
or translation text was used. The [protocol](../PROTOCOL.md) and scorer were
committed before collection (dc6dd92). This is a feasibility study.

| Published purpose | Recorded steps | Boundary |
|---|---|---|
| [Train an image classifier](https://blog.google/innovation-and-ai/products/teachable-machine/) | Teachable Machine, Advanced, epochs 50 to 75, Reset Defaults to 50 | Training stayed disabled without samples. A reset to defaults is different from undoing an arbitrary edit. |
| [Select translation languages](https://support.google.com/translate/answer/6142478?hl=en&co=GENIE.Platform%3DDesktop) | Google Translate, Spanish to English, swap, swap back | With automatic detection the swap button was disabled. The triple loses this prerequisite. |
| [Translate text](https://explore.microsoft.com/en-us/bing/features/translator/) | Bing Translator, same explicit pair and two swaps | Matching language pairs say nothing about routing or translation quality. |

The purpose statements are vendor descriptions. The reversible-setting criterion
is ours. Two vendors, three tools, one observer and one session per tool.
The [notes](../research/controls/observations.json) are manually transcribed,
not independently attested browser receipts. No supplier drift is established.

## Reproduce from the checkout

~~~sh
python research/controls/replay.py
PYTHONPATH=. python research/controls/align.py
~~~

The scorer receives shuffled equality codes only. No tool name, key or expected
result is passed. Two identical observations for the translators cannot distinguish
their workflows. The observer knew the tools. This is scorer blinding only.

| Condition | Correct visible decisions | Wrong | Unknown |
|---|---:|---:|---:|
| Three real sessions, edit and return | 6 | 0 | 0 |
| First observation removed | 0 | 0 | 6 |
| Middle removed | 0 | 0 | 6 |
| Last removed | 3 | 0 | 3 |
| Derived interrupted sequences | 6 | 0 | 0 |

Only the first row is live. A failure to return in the interrupted sequence
describes the sequence, not a broken button. The scorer always abstains on internal
effects by design. There is no estimate of real-world sensitivity.

## Exact goals after unblinding

The generic rule accepts any intermediate value different from the first.
Replacing the middle with an incorrect value in all three traces still passes
that rule. The additional multi-source check compares each recorded position
with an explicit expected value. It uses LIM's file adapter, verified batch
ledger and goal engine on local notes. Replay timestamps describe replay.
An independent execution source is deliberately absent for each tool.

| Replay | Met | Unmet | Unknown |
|---|---:|---:|---:|
| As recorded | 9 | 0 | 3 |
| Wrong middle | 6 | 3 | 3 |
| Missing middle | 6 | 0 | 6 |

The exact goals were specified after inspection. Validate them prospectively
before claiming performance. To assess drift, repeat the same initial conditions,
role, language and action sequence on later dates. Record preconditions, action
identity and state separately. Never treat a tester's change as vendor drift.

## Review a mapping

~~~sh
eai-lim review research/controls/proposals.json --out review.html
~~~

Open the local HTML file, inspect current and proposed concepts, record decisions
and export JSON. The sample includes an existing binding, a fictional candidate
path and an incompatible layer. Only compatible proposals allow a decision.
Check meaning, unit and scope manually. The export carries registry and proposal
fingerprints. It grants no authority and changes no mappings. Review the JSON in
a pull request before updating the registry. The command refuses to overwrite a file.

## Verify the intended route

Define the ordered actions and visible states before collecting observations.
Use a distinct protocol ID for each version, starting condition and scope.
Keep the expected file separate from the trace. For a runnable example:

~~~sh
eai-lim route research/controls/route.json research/controls/trace.json
~~~

Exit 0 means the supplied steps matched, 1 means a known mismatch, 3 means unknown
and 2 means invalid input. Mismatch positions start at 1. The result includes
fingerprints of both inputs. A recorder must explicitly attest completeness.
An extra or skipped action in a complete record is a mismatch. For collection
loss set complete to false, or use null at a known missing position. A missing
contract in the Python evaluator leaves the route unknown. A generic edit or
restore signal can never certify an expected route.

The evaluator trusts the recorder's protocol label, completeness and action names.
It cannot discover unreported actions or prove that a state reached the backend.
A sequence may satisfy several different goals. Matching one route establishes
only the supplied criteria. Separate allowed alternatives need separate contracts.

Run `PYTHONPATH=. python research/controls/route_check.py` from the checkout.
After fixing the scorer at 92a4502, ten synthetic sequences each produced
one matching, six mismatching and three incomplete cases. The blinded subprocess
classified all 100 as expected. These correlated variations test deterministic
rules, not sensitivity in the field. The three historical observations were
also replayed with action labels reconstructed from the notes. All three matched.
All three wrong-middle substitutions failed. This is retrospective.
