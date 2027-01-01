"""Generate new simulated traces using the exact EAIwork exporter (not live workers).
See SERIES.md for setup. Detector gets JSONL only; labels remain in separate process.
"""
import hashlib, json, random, subprocess, sys
from pathlib import Path
from collections import Counter
from longitudinal import capture, digest

ROOT=Path(__file__).resolve().parent
WORK=ROOT.parent/"work"
ALERT={"structural_drift","progressive_drift","instability"}


def predict():
    from drift import assess
    from longitudinal import assess_series
    for line in sys.stdin:
        rows=json.loads(line)
        try:
            old=assess(*(o["trace"] for o in rows[:3]))
            previous=bool(old.get("repeated"))
            late=bool(assess(*(rows[i]["trace"] for i in [0,-2,-1])).get("repeated"))
        except (ValueError,TypeError,KeyError):
            previous=False;late=False
        result=assess_series(rows)
        print(json.dumps({"previous_alert":previous,"previous_last_alert":late,"result":result},sort_keys=True))


def generate():
    src=(WORK/"tests/lim-pairs.ts").read_text().split("for(const [i,v]")[0]
    src=src.replace('variant:string)', 'variant:string, n:number)')
    src=src.replace('"run-final"', '"run-final-"+n').replace('"run-first"', '"run-first-"+n')
    src=src.replace('2+i%8','6+i%4')
    src=src.replace('variant==="rewire"?(from+1)%ids.length:from',
                    'variant.startsWith("source")?(from+Number(variant.slice(6)))%ids.length:variant==="rewire"?(from+1)%ids.length:from')
    src=src.replace('variant==="evidence"?["atom-replacement"]:["atom-original"]',
                    'variant.startsWith("link")?["atom-"+variant.slice(4)]:variant==="evidence"?["atom-replacement"]:["atom-original"]')
    src=src.replace('variant==="version"||variant==="oneoff"?"2.0":"1.0"',
                    'variant.startsWith("ver")?variant.slice(3)+".0":variant==="oneoff"?"2.0":"1.0"')
    src+='\nfor(const [i,vs] of JSON.parse(process.argv[2])) console.log(JSON.stringify(vs.map((v:string,n:number)=>pair(i,v,n)[1])));\n'
    filename=WORK/"tests/lim-series-generated.ts";filename.write_text(src)
    # Pattern names and expected states are never passed to the predictor.
    plans=[
      ("persistent_dependency","plan/target","structural_drift",["base","base","dependency","dependency","dependency"]),
      ("persistent_kind","plan/target","structural_drift",["base","kind","kind","kind","kind"]),
      ("persistent_preference","preference","structural_drift",["base","base","preference","preference","preference"]),
      ("persistent_wiring","source/target","structural_drift",["base","rewire","rewire","rewire","rewire"]),
      ("persistent_worker","worker","structural_drift",["base","ver4","ver4","ver4","ver4"]),
      ("persistent_evidence","evidence/target","structural_drift",["base","link2","link2","link2","link2"]),
      ("rolling_worker","worker","progressive_drift",["base","ver2","ver3","ver4","ver5"]),
      ("rolling_source","source/target","progressive_drift",["base","base","source1","source2","source3"]),
      ("rolling_links","evidence/target","progressive_drift",["base","link2","link3","link4","link5"]),
      ("alternating_worker","worker","instability",["base","ver3","base","ver3","base"]),
      ("alternating_wiring","source/target","instability",["base","rewire","base","rewire","rewire"]),
      ("alternating_evidence","evidence/target","instability",["base","link2","link3","link2","link3"]),
      ("temporary_worker","worker","temporary",["base","ver3","ver3","base","base"]),
      ("temporary_wiring","source/target","temporary",["base","rewire","base","base","base"]),
      ("temporary_links","evidence/target","temporary",["base","link2","link2","link2","base"]),
      ("output_noise","worker","stable",["base","noise","base","noise","base"]),
      ("retry_noise","worker","stable",["base","retry","temporary","retry","base"]),
      ("dependency_order","plan/target","stable",["base","order","base","order","base"]),
      ("missing_source","source/target","unknown",["base","rewire","rewire","rewire","rewire"]),
      ("short_window","preference","signal",["base","base","base","preference","preference"]),
    ]*5
    rng=random.Random(92173207);rng.shuffle(plans)
    ids=rng.sample(range(10000,50000),100)
    rows=list(zip(ids,plans,strict=True))
    raw=subprocess.check_output(["node",filename,json.dumps([(i,vs) for i,(_,_,_,vs) in rows])],cwd=WORK)
    key=[];blind=[]
    for (i,(name,field,expected,_)),line in zip(rows,raw.splitlines(),strict=True):
        traces=json.loads(line)
        if name=="missing_source":
            next(t for t in traces[2]["tasks"] if t["id"]=="target").pop("inputSource")
        if field=="worker":
            field="worker/"+traces[0]["tasks"][i%(6+i%4)]["id"]
        key.append({"id":i,"pattern":name,"field":field,"expected":expected})
        data=[capture(t,scope=f"mission:mission-{i}",method="2d946755:trace-v1",
                      observation_id=f"sim-{i}-{n}",observed_at=f"2027-01-01T10:0{n}:00Z")
              for n,t in enumerate(traces)]
        blind.append(data)
    # Preserve both files, then use a subprocess receiving blind data only.
    outdir=ROOT/"series-evidence";outdir.mkdir(exist_ok=True)
    key_bytes=(json.dumps(key,indent=2,sort_keys=True)+"\n").encode()
    blind_bytes=b"".join((json.dumps(x,sort_keys=True)+"\n").encode() for x in blind)
    (outdir/"labels.json").write_bytes(key_bytes)
    (outdir/"inputs.jsonl").write_bytes(blind_bytes)
    result=subprocess.check_output([sys.executable,__file__,"predict"],input=blind_bytes)
    (outdir/"predictions.jsonl").write_bytes(result)
    counts,old_counts,last_counts,new_counts=Counter(),Counter(),Counter(),Counter()
    errors=[]
    for k,line in zip(key,result.splitlines(),strict=True):
        prediction=json.loads(line)
        states=prediction["result"].get("fields",{})
        actual=states.get(k["field"],{}).get("state","unknown")
        expected=k["expected"]
        counts[(expected,actual)]+=1
        for counter,alert in [(old_counts,prediction["previous_alert"]),(last_counts,prediction["previous_last_alert"]),
                              (new_counts,any(f["state"] in ALERT for f in states.values()))]:
            counter[("T" if (expected in ALERT)==alert else "F")+("P" if alert else "N")]+=1
        if expected != actual:
            errors.append({**k,"actual":actual})
    report={"detector_sha256":hashlib.sha256((ROOT/"longitudinal.py").read_bytes()).hexdigest(),
      "inputs_sha256":hashlib.sha256(blind_bytes).hexdigest(),
      "labels_sha256":hashlib.sha256(key_bytes).hexdigest(),
      "predictions_sha256":hashlib.sha256(result).hexdigest(),
      "cases":len(key),"observations":sum(len(r) for r in blind),
      "confusion":[{"expected":a,"actual":b,"count":n} for (a,b),n in sorted(counts.items())],
      "old_binary":dict(old_counts),"old_last_binary":dict(last_counts),"new_binary":dict(new_counts),"errors":errors,
      "source":"E-AI-MODEL/EAIwork-@2d9467552ca3ad32b03cf112ccb1f7cbb7f287e6",
      "limitations":"Author-designed simulations; labels withheld from prediction subprocess, not independently designed field validation."}
    (outdir/"result.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    print(json.dumps(report,indent=2))

if __name__=="__main__":
    predict() if sys.argv[1:]==["predict"] else generate()
