"""Run from LIM root. See LONGITUDINAL.md for sibling checkout preparation."""
import hashlib, json, random, subprocess, sys
from pathlib import Path
from collections import Counter

def digest(data):
    return hashlib.sha256(data).hexdigest()

if sys.argv[1:] == ["predict"]:
    from structural import screen
    from drift import assess
    for line in sys.stdin:
        a,b,c = json.loads(line)
        x = screen(a,b)
        old = "changed" in [x["plan"],x["preference"],*x["workers"].values(),*x["input_sources"].values()]
        pair = assess(a,b)
        triple = assess(a,b,c)
        print(json.dumps([old,bool(pair["declared_changes"]),bool(triple["repeated"]),
                          triple["repeated"],[k for k,v in triple["fields"].items() if v=="signal"]]))
    sys.exit()

original = Path("../work/tests/lim-pairs.ts").read_text()
src = original.split("for(const [i,v]")[0].replace('variant:string)', 'variant:string, n:number)')
src = src.replace('"run-final"', '"run-final-"+n').replace('"run-first"', '"run-first-"+n')
src = src.replace('variant==="evidence"?', 'variant==="drop"?[]:variant==="add"?["atom-original","atom-extra"]:variant==="evidence"?')
src = src.replace('?"2.0":"1.0"', '?"2.0":variant==="third"?"3.0":"1.0"')
src += """
for(const [i,vs] of JSON.parse(process.argv[2]))
  console.log(JSON.stringify(vs.map((v:string,n:number)=>pair(i,v,n)[1])));
"""
generator = Path("../work/tests/lim-generated.ts")
generator.write_text(src)
rng = random.Random(531970)
if sys.argv[1:] == ["replay"]:
    variants = "inline rewire dependency kind version preference combo noise retry temporary order unchanged evidence oneoff".split()*7+["inline","rewire"]
    random.Random(84217).shuffle(variants)
    rows = [(i,v,v not in "noise retry temporary order unchanged oneoff".split(),
             ["base",v,"base" if v=="oneoff" else v]) for i,v in enumerate(variants,101)]
else:
    stable = "inline rewire dependency kind version preference combo evidence add drop".split()
    controls = "noise retry temporary order unchanged".split()
    patterns = [(v,True,[v,v,v]) for v in stable]+[(v,False,[v,v,v]) for v in controls]
    patterns += [("oneoff",False,["version","base","base"]),
                 ("two_runs",False,["version","version","base"]),
                 ("revert_link",False,["drop","base","base"]),
                 ("rolling",True,["version","third","third"]),
                 ("switched_source",True,["inline","rewire","rewire"])]
    patterns *= 5
    rng.shuffle(patterns)
    rows = [(i,v,y,["base"]+vs) for i,(v,y,vs) in zip(rng.sample(range(1001,9900),100),patterns,strict=True)]
print("key",digest(json.dumps(rows).encode()),flush=True)
raw = subprocess.check_output(["node",generator,json.dumps([(i,vs) for i,_,_,vs in rows])])
blind = b"".join(json.dumps(json.loads(line)[:3]).encode()+b"\n" for line in raw.splitlines())
out = subprocess.check_output([sys.executable,__file__,"predict"],input=blind)
print("predictions",digest(out))
for col in range(3):
    score,errors = Counter(),Counter()
    for (_,v,y,_),p in zip(rows,map(json.loads,out.splitlines()),strict=True):
        score[("T" if y==p[col] else "F")+("P" if p[col] else "N")]+=1
        if y!=p[col]: errors[v]+=1
    print(col,score,errors)

# Post-hoc sensitivity check. Keep baseline, slide the two later observations.
if sys.argv[1:] == ["follow"]:
    delayed = b"".join(json.dumps([t[0],t[2],t[3]]).encode()+b"\n" for t in map(json.loads,raw.splitlines()))
    revised = subprocess.check_output([sys.executable,__file__,"predict"],input=delayed)
    counts = Counter()
    for (_,_,y,_),p in zip(rows,map(json.loads,revised.splitlines()),strict=True):
        counts[("T" if y==p[2] else "F")+("P" if p[2] else "N")]+=1
    print("post-hoc",counts)
