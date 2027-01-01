"""From the repository root: PYTHONPATH=. python research/field040/replay.py"""
import json
import random
import subprocess
import sys
from pathlib import Path
from collections import Counter, defaultdict

if sys.argv[1:] == ["score"]:
    from eai_lim.route import evaluate
    for line in sys.stdin:
        result = evaluate(*json.loads(line))
        assert result["internal_effect"] == "unknown"
        print(result["route"])
    sys.exit()

root = Path(__file__).parent
read = lambda file: json.loads((root/file).read_text())
raw = read("readings.json")
rng = random.Random(94021)
cases = []
for tool in ("activation","unit","size"):
    contract = read(tool+".json")
    codes = {}
    def code(v):
        return codes.setdefault(v,str(rng.getrandbits(64)))
    def add(group,values,complete=True):
        trace = dict(id=contract["id"],complete=complete,
                     steps=[dict(action="select",state=v) for v in values])
        cases.append((group,tool,key,expected,contract,trace))
    contract["id"] = code(contract["id"])
    for step in contract["steps"]:
        step["state"] = code(step["state"])
    for key,seq in zip(("normal","wrong","detour"),raw[tool],strict=True):
        expected = "met" if key=="normal" else "not_met"
        v = [code(x.split(" [")[0].strip().lower().removesuffix("px")) for x in seq]
        add("checkpoints",v)
        if key=="detour":
            add("hidden",v[:1]+v[2:])
            add("flagged",v[:1]+v[2:],False)
        if key=="normal":
            add("lost_normal_step",v[::2])
            add("flagged_normal",v[::2],False)
        if tool=="size":
            idx = ("normal","wrong","detour").index(key)
            keys = [v[0]] + [code(str(i)) for i in raw["size_key_readings_after_start"][idx]]
            add("every_key",keys)
            turns = [a for p,a,b in zip(keys,keys[1:],keys[2:]) if p==b]
            add("turns_only",[keys[0],*turns,keys[-1]])

rng.shuffle(cases)
payload = "".join(json.dumps([c,t])+"\n" for *_,c,t in cases)
out = subprocess.check_output([sys.executable,__file__,"score"],input=payload,text=True)
counts = defaultdict(Counter)
for (group,tool,key,truth,_,_),result in zip(cases,out.splitlines(),strict=True):
    label = "unknown" if result=="unknown" else ("TP" if truth=="not_met" else "FP") if result=="not_met" else ("TN" if truth=="met" else "FN")
    counts[group][label]+=1
    print(group,tool,key,result,label)
print(json.dumps(counts,sort_keys=True))
