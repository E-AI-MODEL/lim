"""Actual boundary check on 4,100 synthetic same-scope states."""
import json,time
from pathlib import Path
from lim_vector import VectorStore
from coordinate_index import CoordinateIndex,IndexUnavailable,exact_fallback
s=VectorStore()
codes=[]
for i in range(4100):
    codes.append(s.add_projection(scope="test",method="synthetic",observation_id=str(i),observed_at="2027-01-01T00:00:00Z",fields={"id":i,"group":"A" if i%2==0 else "B","constant":True},source_sha="a"*64))
query=codes[0].rsplit(".",1)[0];series=query.rsplit(".",1)[0]
try:CoordinateIndex(s,series);raise AssertionError("cache bound was not enforced")
except IndexUnavailable as e:reason=str(e)
times=[]
for _ in range(10):
    t=time.perf_counter();res=exact_fallback(s,query,required_fields=["group"],limit=10);times.append(time.perf_counter()-t)
expected=exact_fallback(s,query)["results"]
assert expected==s.nearest(query)
assert len(res["results"])==10 and res["results"][0]["similarity"]==1.0 and all(x["similarity"]>=0.5 for x in res["results"])
# Independent explicit filter of all packed states, ranked by known Jaccard.
known={("id",0),("group","A"),("constant",True)}
scores=[]
for i,c in enumerate(codes):
    if i%2:continue
    values={("id",i),("group","A"),("constant",True)}
    scores.append((-(len(known&values)/len(known|values)),c.rsplit(".",1)[0]))
assert [x["cluster"] for x in res["results"]]==[cid for _,cid in sorted(scores)[:10]]
out={"source":"synthetic-boundary-test","states":4100,"cache_rejection":reason,"exact_unfiltered_parity":True,"explicit_required_filter_parity":True,"fallback_median_ms":sorted(times)[len(times)//2]*1000}
Path("project-evidence/fallback.json").write_text(json.dumps(out,indent=2)+"\n")
print(out);s.close()
