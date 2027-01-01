# Paired benchmark: structural change alerts

12 development pairs, then 100 held-out pairs (58 changes, 42 controls). Each pair uses the same two simulated EAIwork mission states exported twice. No live workers. Inputs include declared plan changes on queued tasks. Seed 84217, 14 repeated scenario families, two unseen families. Labels stayed in the parent process until both detectors produced predictions. Same author, no independent validation. Unknown fields do not trigger alerts and a missed positive counts as FN.

| Detector | Export | TP | FN | FP | TN |
|---|---|---:|---:|---:|---:|
| Original | Original |28|30|14|28|
| Original | Extended |44|14|14|28|
| Completed attempts + preference | Original |28|30|7|35|
| Completed attempts + preference | Extended |51|7|7|35|

Any change of plan, worker tuple, input source or declared preference triggers a candidate. Route alone does not. Seven combined cases count once. The new export adds 16 isolated source changes and seven preference changes for the revised detector. The seven misses were changed evidence links. Seven one-off completed worker substitutions were scored as false alarms for persistence. The fixture makes a one-off and permanent version change observationally equivalent. The difference is assigned by scenario design, not verified by future observations. A changed tuple is a real observation but no proof of persistent drift. No inference to field accuracy.

Prediction digest (SHA-256 of JSON-encoded prediction stream): 717c94623761f0aa5517ba0509ac52b2aec457841d8143cc678ab346929e833c
