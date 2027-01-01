# Repeated process observations

Use python drift.py with one JSON array [baseline,current,follow] per line on stdin.
Use two entries for screening. The caller must supply distinct, chronological exports
of the same mission, method, task identities and evidence ID namespace.
A snapshot copied twice cannot establish persistence. Worker comparisons reject reused
run IDs per task. Independent observation provenance for declared settings is caller-owned.
A changed evidence ID set indicates a link change only. Regenerated IDs can mislead.
Empty sets count, missing data stays unknown. Task ID changes are incomparable.
Only plan, sources, evidence links, preference and completed worker identities are covered.
A repeated field is a repeated deviation from baseline, never a judgment about learning,
intent, permanence or quality. Route-only changes are outside this decision.
The original lim.py and structural.py interfaces remain unchanged.

## Replication
In a disposable sibling ../work checkout of E-AI-MODEL/EAIwork- at 2d9467552ca3ad32b03cf112ccb1f7cbb7f287e6:
copy research/lim/lim-pairs.ts.txt to tests/lim-pairs.ts and export
git show b86df0f:packages/operations/src/trace.ts > packages/operations/src/baseline.ts.
From LIM root use Node 24 and Python 3.12:
    python -m unittest
    python benchmark.py replay
    python benchmark.py
    python benchmark.py follow
The harness generates ../work/tests/lim-generated.ts. No live workers.
Detector fixed at d47f5dc before new cases. Replay reconstructs the earlier mix
with distinct run IDs and simulated follow-ups. Original screen TP/FN/FP/TN
51/7/7/35. New declared changes alone 51/7/0/42 (misses worker versions).
With follow-up 58/0/0/42. The original pairs alone cannot resolve one-off vs persistent.

New seed 531970, 20 patterns x 5 missions. Same author, hidden labels and fourth
observation withheld from prediction subprocess, not an independent field sample.
Predictions SHA256 add9b381359c44a039c3df683179787a8af45007a3e9de2a0090630f1f103d88.
Positive means persistent change by scenario design. Unknown does not count as an alert.

| rule | TP | FN | FP | TN |
|---|---:|---:|---:|---:|
| old screen A,B |45|15|10|30|
| declared A,B |50|10|5|35|
| repeated A,B,C |50|10|5|35|

Five temporary workers lasted two observations. Five rolling versions and five
successive input switches did not repeat the exact new value. The latter are
variable, not stable. Post-hoc A,C,D yields 60/0/0/40 by construction of these
trajectories. Do not treat this as new validation.

## External configuration
Fetch action.yml at https://github.com/actions/checkout for v4.2.2, v5.0.0,
v6.0.0 and v6.0.1. With PyYAML installed run
python action_probe.py v4.2.2.yml v5.0.0.yml v6.0.0.yml v6.0.1.yml
The declared runs.using changed from node20 to node24 and stayed there.
Both main and post stayed dist/index.js. This verifies a release configuration
change only. Runtime execution, hidden behavior and alignment remain unknown.
