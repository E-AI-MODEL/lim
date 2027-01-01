# Independent repeat of LIM 0.6 cross-channel checks

**Engine:** `25ec92c6edd7c3c1a3be193c2250dd0efa371ede`, frozen before this repeat. This audit was performed separately from the original field060 run. It uses three existing public tools without account access, source code, network or internal-state inspection. The controls were deliberately operated; the conditions are labels for operator interventions, not a judgment of the external products. One browser and one observer; two UI readbacks share a UI origin. The action log and readback are distinct capture paths, not proof of independent producers. No claim about runtime effects, external provider drift or general error rates.

## Results

Nine actual routes, recorded across TensorFlow Playground, UnitConverters and Google Fonts from 09:04:29 to 09:06:51 UTC on 1 January 2027. The slider starts at 40 on the fresh page; endpoints at 32 already selected in two later routes are explicit starting checkpoints, not fabricated focus losses. Later slider endpoints use verified key operations, visible values and actual loss of focus. Raw motion without confirmation remains unresolved.

| Scenario | LIM 0.5 | LIM 0.6 | 0.6 coverage |
|--|--|--|--:|
| Complete endpoint records (9 actual routes) | 3 TN, 6 TP | 3 TN, 6 TP | 9/9 |
| One display misses a step before sealing (6 derived) | 3 FP, 3 FN | 3 TN, 3 TP | 6/6 |
| Both displays miss it (6 derived) | 3 FP, 3 FN | 6 unknown | 0/6 |
| Action path alone misses it (6 derived) | 3 TN, 3 TP | 6 unknown | 0/6 |
| All channels miss the same event (6 derived) | 3 FP, 3 FN | 3 FP, 3 FN | 6/6 |
| Fonts raw unconfirmed movement (3 derived) | 3 unknown | 3 unknown | 0/3 |

0.6 eliminates all six wrong outcomes without dropping coverage **when an intact action record and a full agreeing display witness exist**. Partial records are corroborated, not retroactively restored. Where every channel misses the same event, neither version can distinguish the true histories. When only the action log is incomplete or both display paths omit an event, 0.6 declines to judge instead of inferring the missing state. The latter is a deliberate loss of coverage, not an improvement in the number of detected deviations.

Separate controlled enumeration: all 1,638 single-event deletions from every sequence of length 2–5 over three states, compared against `aba`. One display omission with an intact witness: 1,638/1,638 correct; both displays omitted: 1,638 unknown; action only omitted: 1,638 unknown; all omitted: 1,623 correct, 3 FP, 12 FN. This is a finite deterministic test space, not 1,638 actual tool trials. Replays of the original field050 checkpoints reproduce the same conditional result, separately.

## What the sources contributed

- NGBSE `ngbse/ledger.py`: distinguish recorded information from truth; preserve source-bound receipts.
- NGBSE `ngbse/gaps.py`: detect missing observations without treating unknown as negative.
- Project SIL `backend/sil_explorer/chain.py`: compare information across transfer stations and retain lineage.
- Project SIL `backend/sil_explorer/silence.py`: absence can be silent before the first capture; corroboration is conditional on observable independent channels.

The 0.6 policy uses reviewed collector and origin identifiers and explicitly rejects shared action/display origin, contradictions and missing witnesses. It does not authenticate these identities or prove the channels are complete, independent or synchronized merely because a policy names them. Further progress requires actual independent source bindings or an observable downstream effect, not additional copies of the same view.

## Replay

From the repository root:

```sh
PYTHONPATH=. python research/field060-independent/full-replay.py
PYTHONPATH=. python research/field060-independent/exhaustive.py
python -m unittest -q
```

The scored subprocess receives pseudonymized ordered contract and trace records, not tool names or expected classes. Results are evaluated against the external operator labels only after scoring. `full-results.json` and `exhaustive-results.json` contain the recorded outputs. The three compact recordings contain only the measured control values and timestamps. `plan.md` and `plan-addendum.md` record the local prospective procedures; they were hashed before opening the respective tools but were not globally timestamped. Raw motion events are kept separately from explicit endpoints. No external page assets or personal data are retained.

## Example

The CLI expects a reviewed route contract, a policy with the contract's hash and collector/origin identifiers, and a channel map containing a sealed stream per source. Create locally with Python and inspect the policy before use:

```python
import json
from pathlib import Path
from eai_lim.observe import seal
from project_config import hash_json

contract = {"schema": "lim-route-v1", "id": "example", "steps": [
    {"action": "select", "state": "a"},
    {"action": "select", "state": "b"}]}
policy = {"schema": "lim-crosscheck-v1", "run": "sample",
          "contract_sha256": hash_json(contract), "sources": {
              "actions": {"role": "action", "collector": "op-log", "origin": "operator"},
              "display": {"role": "display", "collector": "ui-log", "origin": "ui"}}}
channels = {}
for key in policy["sources"]:
    stream = {"schema": "lim-observation-v1", "id": "example",
              "run": "sample/" + key, "complete": True, "events": [
                  {"seq": 1, "kind": "selection", "state": "a"},
                  {"seq": 2, "kind": "selection", "state": "b"}]}
    channels[key] = {"stream": stream, "receipt": seal(stream)}
for key, value in (("contract", contract), ("policy", policy), ("channels", channels)):
    Path(key + ".json").write_text(json.dumps(value))
```

```sh
eai-lim crosscheck contract.json policy.json channels.json
```

This synthetic quickstart returns `met` because its defined streams agree; in real use independently collect and retain original source receipts at capture rather than sealing a reconstruction.
