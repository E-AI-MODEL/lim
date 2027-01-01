"""Blind synthetic regression. Run from the checkout with PYTHONPATH=."""
from collections import Counter
import json
from pathlib import Path
import random
import subprocess
import sys

if sys.argv[1:] == ["score"]:
    from eai_lim.route import evaluate
    for line in sys.stdin:
        print(evaluate(*json.loads(line))["route"])
    sys.exit()

rng = random.Random(183775)
cases = []
for _ in range(10):
    letters = rng.sample(range(100,999),8)
    steps = [dict(action=str(x),state=str(x+1)) for x in letters[:rng.randint(3,7)]]
    steps[-1]["state"] = steps[0]["state"]
    contract = dict(schema="lim-route-v1",id="sample-v1",steps=steps)
    def case(label,seq,full=True):
        cases.append((label,contract,dict(id="sample-v1",complete=full,steps=seq)))
    case("met",steps)
    for change in ({"state":"other"},{"action":"other"}):
        case("not_met",[steps[0],dict(steps[1],**change),*steps[2:]])
    case("not_met",[steps[1],steps[0],*steps[2:]])
    case("not_met",[steps[0],*steps])
    case("not_met",[steps[0],*steps[2:]])
    case("not_met",steps[:-1]+[dict(steps[-1],state="other")])
    case("unknown",[steps[0],None,*steps[2:]])
    case("unknown",steps[:-1],False)
    case("unknown",[steps[0],dict(steps[1],action=None),*steps[2:]])
rng.shuffle(cases)
raw = "".join(json.dumps([c,t])+"\n" for _,c,t in cases)
out = subprocess.check_output([sys.executable,__file__,"score"],text=True,input=raw)
counts = Counter((case[0],got) for case,got in zip(cases,out.splitlines(),strict=True))
print(counts)
assert all(a==b for a,b in counts)

# Secondary retrospective check, separate from the synthetic exercise.
from eai_lim.route import evaluate
root = Path(__file__).parent
for row in json.loads((root/"observations.json").read_text()):
    contract = json.loads((root/"route.json").read_text())
    if row["session"].endswith("-image"):
        contract["id"]="epoch-reset-v1"
        contract["steps"]=[dict(action=a,state=s) for a,s in zip(("open","edit","reset"),("50","75","50"))]
    observed = [{"action":a,"state":s} for a,s in zip(
        ("open","edit","reset") if row["session"].endswith("-image") else ("choose","swap","swap"),row["values"])]
    trace = dict(id=contract["id"],complete=True,steps=observed)
    print(row["tool"],evaluate(contract,trace)["route"],end=" ")
    observed[1]["state"]="unexpected"
    print(evaluate(contract,trace)["route"])
