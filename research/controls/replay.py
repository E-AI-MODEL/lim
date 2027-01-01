"""Run from repository root. The scorer sees only de-identified values."""
from pathlib import Path
from collections import Counter
import json
import random
import subprocess
import sys

rows = json.loads(Path(__file__).with_name("observations.json").read_text())
cases = []
for r in rows:
    a,b,c = r["values"]
    for variant, values, truth in [
        ("live",[a,b,c],["met","met"]),
        ("no_initial",[None,b,c],["met","met"]),
        ("no_middle",[a,None,c],["met","met"]),
        ("no_end",[a,b,None],["met","met"]),
        ("interrupted",[a,b,b],["met","not_met"])]:
        cases.append((variant,r["tool"],values,truth))
random.Random(87316).shuffle(cases)
def mask(values):
    codes = {}
    return {k:None if v is None else codes.setdefault(v,str(len(codes)))
            for k,v in zip(("initial","changed","restored"),values,strict=True)}

payload = "".join(json.dumps(mask(item[2]))+"\n" for item in cases)
out = subprocess.check_output([sys.executable,"-m","eai_lim.surface"],input=payload,text=True)
counts = {}
for (kind,tool,_,truth),line in zip(cases,out.splitlines(),strict=True):
    pred = json.loads(line)["criteria"]
    assert pred["internal_effect"]=="unknown"
    score = counts.setdefault(kind,Counter())
    for name,expected in zip(("edit","restore"),truth):
        score["unknown" if pred[name]=="unknown" else "correct" if pred[name]==expected else "wrong"]+=1
print(json.dumps(counts,sort_keys=True,indent=2))
