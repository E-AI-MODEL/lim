# LIM 0.4.0 field trial · 2027-01-01

[Pre-registration and contracts](https://github.com/E-AI-MODEL/lim/tree/9eb7afb5de884008b917552193c9a20a232676d4/research/field040) · [Tested main](https://github.com/E-AI-MODEL/lim/tree/e9ed5d914fed00e46f5967314fa16a07ff23915a) · [Readings](readings.json)

## Nine live routes

One desktop session per tool, three consecutive trials per session. The operator
read the selected control after every step. No source, network, internal state,
account or model output was used. The prescribed deviations were deliberately
performed by the tester. They do not indicate supplier faults or time drift.

| Public tool | Normal | Wrong middle | Extra selection |
|---|---|---|---|
| [TensorFlow Playground](https://playground.tensorflow.org/) | ReLU → Tanh → ReLU | Sigmoid replaces Tanh | Sigmoid before Tanh |
| [Google Fonts](https://fonts.google.com/) | 32 → 48 → 32 px | 40 replaces 48 | 40 before 48 |
| [UnitConverters](https://www.unitconverters.net/length-converter.html) | meter → kilometer → meter | centimeter replaces kilometer | centimeter before kilometer |

Rows are in this trial order within each tool in readings.json. The initial selection
was read again even when it matched the previous end. The converter used the target
list. Fonts had no 48 preset. We used the same font size slider for all three
routes (setup 40 to 39 to 32, then observed each arrow press). The recorded
checkpoints are operator-selected endpoints. A checkpoint does not prove a distinct
click. In particular, no extra click was needed to start again at 32.

## Detection results

A positive is an observed deviation from the prescribed route. Unknown is counted
separately. Only the first row represents the nine trials. The other rows reuse
these trials. They must not be pooled as independent evidence.

| Representation | Detected | Correct normal | False alarms | Missed | Unknown |
|---|---:|---:|---:|---:|---:|
| Operator checkpoints | 6 | 3 | 0 | 0 | 0 |
| Extra event silently removed | 0 | 0 | 0 | 3 | 0 |
| Same loss flagged | 0 | 0 | 0 | 0 | 3 |
| Normal middle silently removed | 0 | 0 | 3 | 0 | 0 |
| Same loss flagged | 0 | 0 | 0 | 0 | 3 |
| Fonts, every key as a selection | 2 | 0 | 1 | 0 | 0 |
| Fonts, endpoints and direction changes | 1 | 1 | 0 | 1 | 0 |

The final four rows are exploratory. Feeding all key events to a checkpoint
contract creates a false alarm on the normal route. The normal and detour runs
have identical ordered key readings, including 40. The deliberate pause exists
in the operator notes only. Turning points cannot recover that missing distinction.
Do not infer intent from a value crossing. Require separate confirmation evidence
when a deliberate selection matters. Treat ambiguous event coverage as unknown.

## Reproduce

From the checkout run `PYTHONPATH=. python research/field040/replay.py`.
The scorer subprocess receives shuffled contracts and reported steps with
consistently masked state values and IDs. Tool names, trial labels and expected
decisions stay outside the scorer. The same operator designed the cases and
transcribed UI states. This was scorer-blind, without independent adjudication.
The tool tests equality against supplied expectations. It cannot verify the
recorder's completeness assertion, omitted actions, backend effects, or the
supplier's intended goals. Three normal routes cannot establish a field error rate.
