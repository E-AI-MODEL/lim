"""Controlled test: neutral geometry acceleration, and explicitly constrained relevance.
No claim of semantic relevance without a declared query requirement.
"""
import json
import random
import time
import statistics
import tempfile
from pathlib import Path
from lim_vector import VectorStore,code,h
from coordinate_index import CoordinateIndex
from benchmark_vector import projection,expanded

ROOT=Path(__file__).parent
OBS=ROOT/"series-evidence"/"inputs.jsonl"


def stats(times):
    return {"median_ms":round(statistics.median(times),5),"p95_ms":round(sorted(times)[max(0,int(len(times)*.95)-1)],5)}


def time_call(fn,args):
    t=time.perf_counter_ns();result=fn(*args);return result,(time.perf_counter_ns()-t)/1e6


def geometry(records,label):
    with tempfile.TemporaryDirectory() as td:
        db=Path(td)/"lim.sqlite"
        s=VectorStore(db); ids=[]
        for r in records:ids.append(s.add_projection(**r))
        clusters=sorted({x.rsplit(".",1)[0] for x in ids})
        rng=random.Random(842926)
        queries=rng.sample(clusters,min(100,len(clusters)))
        baseline=[];warm=[];cold=[];build=[];max_cache=0
        # Identical candidate set and scoring; exact ranked results compared once
        # for each distinct query before timing. A new cache is built only once per series.
        caches={}
        for q in queries:
            prefix=q.rsplit(".",1)[0]
            if prefix not in caches:
                c,elapsed=time_call(CoordinateIndex,(s,prefix));caches[prefix]=c;build.append(elapsed)
                max_cache=max(max_cache,c.footprint())
            assert caches[prefix].search(q)["results"]==s.nearest(q)
            c,elapsed=time_call(CoordinateIndex,(s,prefix))
            _,search=time_call(c.search,(q,));cold.append(elapsed+search)
        for rep in range(3):
            rng.shuffle(queries)
            for q in queries:
                prefix=q.rsplit(".",1)[0];c=caches[prefix]
                if rep%2:
                    _,w=time_call(c.search,(q,));_,b=time_call(s.nearest,(q,))
                else:
                    _,b=time_call(s.nearest,(q,));_,w=time_call(c.search,(q,))
                baseline.append(b);warm.append(w)
        result={"dataset":label,"observations":len(ids),"cluster_count":len(clusters),"exact_nearest_parity":len(queries),
                "baseline":stats(baseline),"cache_warm":stats(warm),"cache_cold_inclusive":stats(cold),
                "build_per_series":stats(build),"max_cache_retained_shallow_bytes":max_cache,
                "database_bytes":db.stat().st_size,"timed_queries":len(warm)}
        s.close();return result


def mutate(key,value,n):
    if key.startswith("plan/"):
        return ["text-normalize" if n%2 else "text-metrics","local",[f"synthetic-source-{n}"]]
    if key.startswith("source/"):return "task:synthetic-source-"+str(n)
    if key.startswith("evidence/"):return ["atom-synthetic-"+str(n)]
    if key.startswith("worker/"):return [["worker",f"{n}.0","adapter"]]
    if key=="preference":return "cloud" if value!="cloud" else "local"
    raise ValueError(key)


def query_cases(base):
    """New controlled relevance cases, including easy, hard, mixed and abstention."""
    basefields=projection(base)["fields"]
    keys=["plan/target","source/target","evidence/target","preference","worker/"+next(k.split("/",1)[1] for k,v in basefields.items() if k.startswith("worker/") and v is not None)]
    rng=random.Random(384117)
    cases=[]
    for i in range(100):
        kind=["easy","hard","mixed","query_missing","no_match"][i//20]
        required=keys[i%len(keys)]
        other=[k for k in keys if k!=required]
        # All values preserve the relevant exporter field's representation.
        query={**basefields}
        if kind=="query_missing":query[required]=None
        scope=f"controlled-query:{i}";method="relevance-fixture-v2"
        rows=[("query",query,None)]
        if kind not in ("query_missing","no_match"):
            for j in range(6):
                fields={**query}
                count={"easy":1,"hard":3,"mixed":1+j%3}[kind]
                for ix,k in enumerate(rng.sample(other,count)):
                    fields[k]=mutate(k,query[k],1000+i*100+j*10+ix)
                # Additional source variation if only the binary preference changed
                if fields in [r[1] for r in rows]:
                    k=next(k for k in other if k!="preference")
                    fields[k]=mutate(k,query[k],200000+i*100+j)
                rows.append((f"relevant-{j}",fields,True))
        for j in range(18 if kind in ("query_missing","no_match") else 12):
            fields={**query,required:mutate(required,query[required],300000+i*100+j)}
            if kind=="easy":
                for ix,k in enumerate(rng.sample(other,2)):
                    fields[k]=mutate(k,query[k],400000+i*100+j*10+ix)
            elif kind=="mixed" and j%2:
                k=rng.choice(other);fields[k]=mutate(k,query[k],500000+i*100+j)
            if fields in [r[1] for r in rows]:
                k=next(k for k in other if k!="preference")
                fields[k]=mutate(k,query[k],600000+i*100+j)
            rows.append((f"distractor-{j}",fields,None if kind=="query_missing" else False))
        for j in range(6):
            fields={**query,required:None}
            k=next(k for k in other if k!="preference")
            fields[k]=mutate(k,query[k],700000+i*100+j)
            rows.append((f"unknown-{j}",fields,None))
        rng.shuffle(rows)
        cases.append((scope,method,required,kind,rows))
    return cases


def relevance(base):
    s=VectorStore();queries=[];label_data={};field_data={}
    for sc,me,required,kind,rows in query_cases(base):
        labels={};query=None;flds={}
        for i,(tag,fields,truth) in enumerate(rows):
            lid=s.add_projection(scope=sc,method=me,observation_id=tag,observed_at=f"2027-01-01T10:00:{i:02}Z",
                                 fields=fields,source_sha=h(["fixture",sc,tag,fields]).hex())
            cid=lid.rsplit(".",1)[0];flds[cid]=fields
            if tag=="query":query=cid
            else:
                if cid in labels and truth!=labels[cid]:raise AssertionError("contradictory fixture label")
                labels[cid]=truth
        assert len(labels)==24 and query not in labels
        queries.append((sc,me,required,kind,query));label_data[query]=labels;field_data[query]=flds
    output=[];baseline_t=[];conditioned_t=[];warm_unconditioned_t=[];cold_t=[];reference_t=[];filter_parity=0
    for sc,me,required,kind,q in queries:
        c,build=time_call(CoordinateIndex,(s,code(sc,me)))
        old,b=time_call(s.nearest,(q,))
        neutral,u=time_call(c.search,(q,))
        t=time.perf_counter_ns()
        new=c.search(q,required_fields=[required])
        elapsed=(time.perf_counter_ns()-t)/1e6
        assert neutral["results"]==old
        # Reference policy: original exact Jaccard over every state, then explicit
        # field equality and known-value check, not the new bitset implementation.
        qv=field_data[q][q][required]
        ref_start=time.perf_counter_ns()
        expected=[] if qv is None else [x for x in s.nearest(q,limit=10000)
            if field_data[q][x["cluster"]].get(required) is not None and field_data[q][x["cluster"]][required]==qv][:10]
        reference_t.append((time.perf_counter_ns()-ref_start)/1e6)
        assert new["results"]==expected
        filter_parity+=1
        baseline_t.append(b);conditioned_t.append(elapsed);warm_unconditioned_t.append(u);cold_t.append(build+elapsed)
        output.append({"query":q,"required":required,"kind":kind,"status":new["status"],
                       "old":[r["cluster"] for r in old if r["cluster"]!=q][:5],
                       "new":[r["cluster"] for r in new["results"] if r["cluster"]!=q][:5]})
    results={}
    for mode in ["old","new"]:
        by_kind={}
        for kind in ["easy","hard","mixed","query_missing","no_match"]:
            relevant=irrelevant=unknown=empty=perfect=0
            for row in [o for o in output if o["kind"]==kind]:
                selected=[label_data[row["query"]][c] for c in row[mode]]
                relevant+=selected.count(True);irrelevant+=selected.count(False);unknown+=selected.count(None)
                empty+=5-len(selected);perfect+=int(len(selected)==5 and all(x is True for x in selected))
            by_kind[kind]={"relevant":relevant,"known_irrelevant":irrelevant,"unknown":unknown,"empty":empty,"perfect_top5":perfect}
        results[mode]=by_kind
    s.close()
    return {"queries":len(queries),"candidates_per_query":24,"query_classes":[x for x in sorted({q[2] for q in queries})],
            "labelled_relevance":results,"explicit_filter_reference_parity":filter_parity,
            "baseline":stats(baseline_t),"neutral_cache":stats(warm_unconditioned_t),
            "conditioned_cache":stats(conditioned_t),"explicit_filter_reference":stats(reference_t),"conditioned_cold_inclusive":stats(cold_t),
            "label_sha256":h(label_data).hex(),"predictions_sha256":h(output).hex(),
            "limitation":"Author-designed controlled relevance tasks: correct candidates satisfy an explicitly chosen requirement. Unknowns counted separately. This establishes constraint fidelity, not independent evidence of semantic relevance."}


if __name__=="__main__":
    histories=[json.loads(line) for line in OBS.read_text().splitlines()]
    result={"geometry":[geometry((projection(x) for h0 in histories for x in h0),"500 exporter projections"),
                         geometry(expanded(histories[0][0],10000),"10000 synthetic scaling projections")],
            "relevance":relevance(histories[0][0])}
    out=ROOT/"coordinate-evidence";out.mkdir(exist_ok=True)
    (out/"benchmark.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    print(json.dumps(result,indent=2))
