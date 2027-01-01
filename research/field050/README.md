# LIM 0.5.0 | Observation quality

[Protocol and frozen detector](https://github.com/E-AI-MODEL/lim/tree/75e9503a875eb3d6c1c49da05d69498dcc49023c/research/field050) · [Earlier contracts](../field040/) · [New observations](readings.json)

## Field results, 2027-01-01

One operator, three fresh desktop pages, nine routes and three additional focus
trials. No account, source inspection or provider cooperation. The scorer saw
shuffled, masked observations and required contracts without case labels.
The same operator ran the tests and transcribed the readings, so blinding
applies only to scoring. The intervening choices were deliberate.
No change by a supplier over time was established.

Endpoint checks used [TensorFlow Playground](https://playground.tensorflow.org/)
activation, [UnitConverters](https://www.unitconverters.net/length-converter.html)
target length unit and [Google Fonts](https://fonts.google.com/) preview size.
Each array holds the normal, wrong middle and detour trial in that order.
For Fonts, keys records every visible arrow step after setup at 32. The extra
tab trials record [keys, size before, focus before, size after, focus after].
Tab was the operator's boundary, verified by loss of focus and unchanged size.
This does not establish an application commit or user intent.

A positive is a route deviation. Each cell gives **0.4 → 0.5**.
Raw 0.4 treats each event as a select, using its unchanged route comparator.
0.5 also consumes event kinds and a retained receipt. Compare the checkpoints
row for the original intended use of 0.4. Do not pool dependent rows.

| Evidence | Detected | Correct normal | False alarms | Missed | Unknown |
|---|---:|---:|---:|---:|---:|
| Nine operator checkpoint routes | 6 → 6 | 3 → 3 | 0 → 0 | 0 → 0 | 0 → 0 |
| Same nine with all slider steps | 6 → 4 | 2 → 2 | 1 → 0 | 0 → 0 | 0 → 3 |
| Three new slider runs with Tab | 2 → 2 | 0 → 1 | 1 → 0 | 0 → 0 | 0 → 0 |
| Six omissions after receipt | 0 → 0 | 0 → 0 | 3 → 0 | 3 → 0 | 0 → 6 |
| Six omissions before receipt, called complete | 0 → 0 | 0 → 0 | 3 → 3 | 3 → 3 | 0 → 0 |
| Six omissions explicitly marked incomplete | 0 → 0 | 0 → 0 | 0 → 0 | 0 → 0 | 6 → 6 |
| Six omissions without receipt | 0 → 0 | 0 → 0 | 3 → 0 | 3 → 0 | 0 → 6 |

The final four rows are controlled replays. The receipt is calculated from
transcribed source readings before simulated transfer, not signed by the browser.
The omission removes the second selection on normal and detour paths and
renumbers events. The detector cannot recover evidence missing at origin.
The raw normal and detour size values were identical. Without confirmation,
0.5 decided 6/9 routes, including 4/6 deviations. Of three normal paths,
two were accepted and one left open. Zero observed false alarms across two
decided normal paths is not a population error rate.

## Reproduce

From the checkout run `PYTHONPATH=. python research/field050/replay.py`.
The earlier comparator is byte-identical to the installed 0.4.0 route module.
The test includes no live captures on replay.

## Design provenance

- [NGBSE ledger](https://github.com/E-AI-MODEL/NGBSE20.3/blob/e6cc7a2a13cff77d4dec655739e460dd4fbb4f98/ngbse/ledger.py) and [gap tests](https://github.com/E-AI-MODEL/NGBSE20.3/blob/e6cc7a2a13cff77d4dec655739e460dd4fbb4f98/tests/test_gaps.py) informed chained receipts, strict fields and explicit capture gaps.
- [SIL chain](https://github.com/E-AI-MODEL/finding-and-footnote/blob/10cb603be38cd6c14dd4a6d75b1f58894478322e/backend/sil_explorer/chain.py) and [silent gaps](https://github.com/E-AI-MODEL/finding-and-footnote/blob/10cb603be38cd6c14dd4a6d75b1f58894478322e/backend/sil_explorer/silence.py) informed comparing stages only when their evidence is present. LIM reuses these design principles with its own canonical hashing and route evaluation. No external runtime dependency.

## Use the observation checker

At capture, save a receipt independently of the forwarded event file.
For example, save this as source.json.

~~~json
{"schema":"lim-observation-v1","id":"size-v1","run":"sample-1","complete":true,
 "events":[{"seq":1,"kind":"selection","state":"32"},
           {"seq":2,"kind":"move","state":"40"},
           {"seq":3,"kind":"move","state":"48"},
           {"seq":4,"kind":"confirm","state":"48"},
           {"seq":5,"kind":"confirm","state":"32"}]}
~~~

~~~sh
eai-lim observe source.json --seal > receipt.json
cp source.json delivered.json
eai-lim observe delivered.json --receipt receipt.json --contract research/field040/size.json
~~~

Use selection for a directly observed discrete choice, move for a transient value,
confirm for an observed boundary and unresolved for an ambiguous event. Use
complete=false on collection loss. The CLI requires a trusted upstream receipt
for a decision. A matching chain proves consistency only. A collector can omit,
mislabel or fabricate observations, or regenerate both files. Keep the receipt
in independent storage and bind each run to a reviewed, versioned protocol.
The existing route command remains available for explicitly curated checkpoints.
