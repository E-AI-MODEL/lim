"""PYTHONPATH=. python research/field050/replay.py from checkout root."""
from collections import Counter, defaultdict
from pathlib import Path
import json
import random
import subprocess
import sys
from eai_lim.observe import SCHEMA, inspect, seal
from eai_lim.route import evaluate

if sys.argv[1:] == ["score"]:
    for line in sys.stdin:
        contract,stream,receipt = json.loads(line)
        old = evaluate(contract,dict(id=stream["id"],complete=stream["complete"],
                       steps=[dict(action="select",state=e["state"]) for e in stream["events"]]))
        new = inspect(contract,stream,receipt)
        print(json.dumps([old["route"],new["route"]]))
    sys.exit()

root = Path(__file__).parent
read = lambda file: json.loads(file.read_text())
raw = read(root/"readings.json")
rng = random.Random(502013)
cases = []
for tool in ("activation","unit","size"):
    plan = read(root.parent/"field040"/(tool+".json"))
    codes = {}
    def code(v):
        return codes.setdefault(str(v).lower().split(" [")[0],str(rng.getrandbits(96)))
    plan["id"] = code(plan["id"])
    for step in plan["steps"]:
        step["state"] = code(step["state"])

    def make(events):
        return dict(schema=SCHEMA,id=plan["id"],run=str(rng.getrandbits(96)),complete=True,
                    events=[dict(seq=i,kind=k,state=code(s)) for i,(k,s) in enumerate(events,1)])

    def add(group,stream,receipt=None):
        cases.append((group,tool,key,plan,stream,seal(stream) if receipt is None else receipt))

    for i,key in enumerate(["normal","wrong","detour"]):
        points = [("selection",v) for v in raw[tool][i]]
        checkpoint = make(points)
        anchor = seal(checkpoint)
        add("checkpoints",checkpoint,anchor)
        if tool=="size":
            add("raw",make([points[0]]+[("move",v) for v in raw["keys"][i]]))
            events=[]
            for keys,before,focused,after,active in raw["tab"][i]:
                events.extend(("move",x) for x in keys)
                ok = focused and not active and before==after
                events.append(("confirm" if ok else "unresolved",after))
            add("tab",make(events))
        else:
            add("raw",checkpoint,anchor)
        if key!="wrong":
            reduced=points[:1]+points[2:]
            # Re-numbering after removal defeats a sequence-only check.
            lossy=dict(make(reduced),run=checkpoint["run"])
            add("after_seal",lossy,anchor)
            add("before_seal",lossy)
            add("known_gap",dict(lossy,complete=False))
            add("no_receipt",lossy,{})
rng.shuffle(cases)
payload="".join(json.dumps(x[3:])+"\n" for x in cases)
out=subprocess.check_output([sys.executable,__file__,"score"],input=payload,text=True)
counts=defaultdict(lambda:defaultdict(Counter))
for (group,tool,key,*_),line in zip(cases,out.splitlines(),strict=True):
    for version,value in zip(("0.4","0.5"),json.loads(line),strict=True):
        label={"met":"TN","not_met":"FP"} if key=="normal" else {"met":"FN","not_met":"TP"}
        counts[group][version][label.get(value,"unknown")]+=1
print(json.dumps(counts,sort_keys=True))
