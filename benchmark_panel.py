"""Label-fixed source-shift regression using actual projected seeds.

The mutations and second captures are synthetic; results are not source findings.
"""
import copy
from datetime import datetime,timezone,timedelta
from decimal import Decimal
import json
from pathlib import Path
from public_panel import PANEL_SOURCES,panel_report,USGS_FIELDS,NOAA_FIELDS,TREASURY_FIELDS

ROOT=Path(__file__).parent
samples=json.loads((ROOT/'panel-evidence/source-examples.json').read_text())
measures={"usgs-earthquakes":USGS_FIELDS[0],"noaa-water-stations":NOAA_FIELDS[0],"treasury-debt":TREASURY_FIELDS[0]}
results={}
for sid,base in samples.items():
    expected={"same":"unchanged_pairs","changed":"changed_pairs","unknown":"unknown_pairs","gap":"gap_pairs","unrelated":None}
    score={k:{"passed":0,"total":20} for k in expected}
    false_positive=miss=0
    delta=timedelta(hours=1) if PANEL_SOURCES[sid]["cadence"]=="hour" else timedelta(days=1)
    for name,want in expected.items():
        for i in range(20):
            a=copy.deepcopy(base);b=copy.deepcopy(base)
            now=datetime(2026,1,1,tzinfo=timezone.utc)+i*delta
            a["observed_at"]=now.isoformat();b["observed_at"]=(now+delta).isoformat();a["id"]="a";b["id"]="b"
            key=measures[sid]
            if name=="changed":
                old=b["fields"][key]
                b["fields"][key]=(not old) if type(old) is bool else (str(Decimal(old)+Decimal("0.01")) if isinstance(old,str) else old+0.1)
            elif name=="unknown":b["fields"][key]=None
            elif name=="gap":b["observed_at"]=(now+2*delta).isoformat()
            elif name=="unrelated":b["scope"]+="_unrelated"
            actual=panel_report([a,b])["sources"][sid]
            ok=(all(actual[x]==(1 if x==want else 0) for x in ("unchanged_pairs","changed_pairs","unknown_pairs","gap_pairs")))
            score[name]["passed"]+=ok
            false_positive+=name!="changed" and actual["changed_pairs"]>0
            miss+=name=="changed" and actual["changed_pairs"]!=1
    results[sid]={"categories":score,"false_positive_changes":false_positive,"missed_known_changes":miss}
out={"methodology":"300 controlled synthetic pairs, 20 per scenario per family, labels set before comparison; three real archived seed records. Not independent human labeling, actual external drift or scientific validation.","results":results}
(ROOT/'panel-evidence/controlled-benchmark.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
print(json.dumps(out,sort_keys=True))
assert all(x["passed"]==x["total"] for r in results.values() for x in r["categories"].values())
