"""Reproducible, local vector-versus-text storage and lookup benchmark.

Run benchmark_series.py first; no live data or users. The scaling dataset derives
from one simulated exporter projection and changes non-personal configuration.
"""
import gzip
import json
import os
import platform
import random
import statistics
import sqlite3
import tempfile
import time
from pathlib import Path
from lim_vector import VectorStore,code,h,canonical,utc
from drift import snapshot
from longitudinal import assess_series

ROOT=Path(__file__).parent
OBS=ROOT/"series-evidence"/"inputs.jsonl"


def projection(record):
    fields,runs=snapshot(record["trace"])
    return dict(scope=record["scope"],method=record["method"],observation_id=record["observation_id"],
                observed_at=record["observed_at"],fields=fields,source_sha=record["trace_sha256"],worker_runs=runs)


def expanded(first,n):
    base=projection(first)
    source=next(k for k in base["fields"] if k.startswith("source/") and base["fields"][k] is not None)
    worker=next(k for k in base["fields"] if k.startswith("worker/") and base["fields"][k] is not None)
    for i in range(n):
        cluster=i%1000
        fields={**base["fields"],source:"task:source-"+str(cluster%10),
                worker:[["synthetic-worker",str(cluster//10%10),"adapter"]],
                "evidence/target":["synthetic-"+str(cluster//100)]}
        sc="synthetic-scale";me="projection-v1"
        yield dict(scope=sc,method=me,observation_id=f"run-{i:05}",observed_at=f"2027-01-01T{i//3600:02}:{i//60%60:02}:{i%60:02}Z",
                   fields=fields,source_sha=h(["synthetic",i,fields]).hex(),worker_runs={worker:{f"r{i}"}})


def timed(fn,iters):
    times=[]
    for arg in iters:
        t=time.perf_counter_ns();fn(arg);times.append((time.perf_counter_ns()-t)/1e6)
    return {"median_ms":round(statistics.median(times),5),"p95_ms":round(sorted(times)[max(0,int(len(times)*.95)-1)],5),"queries":len(times)}


def run(name,records,base_histories=None):
    rng=random.Random(2369)
    with tempfile.TemporaryDirectory() as d:
        p=Path(d);db=p/"vector.db";textdb=p/"text.db";rst=p/"reports.jsonl";pretty=p/"reports.txt"
        store=VectorStore(db); conn=sqlite3.connect(textdb)
        conn.executescript("""
        CREATE TABLE states (scope TEXT,method TEXT,cluster TEXT PRIMARY KEY,fields TEXT NOT NULL);
        CREATE INDEX scope_method ON states(scope,method);
        CREATE TABLE reports (lim_id TEXT PRIMARY KEY,scope TEXT,method TEXT,cluster TEXT,at TEXT,record TEXT NOT NULL);
        CREATE INDEX reports_scope ON reports(scope,method,at);
        CREATE INDEX reports_cluster ON reports(cluster,at);
        """)
        ids=[];cluster_ids=[];t0=time.perf_counter();records=list(records)
        for record in records:
            ids.append(store.add_projection(**record))
        build_vector=time.perf_counter()-t0
        t0=time.perf_counter()
        with rst.open("w") as raw,pretty.open("w") as human,conn:
            for i,(r,lid) in enumerate(zip(records,ids,strict=True)):
                cluster=lid.rsplit(".",1)[0];cluster_ids.append(cluster)
                # Same metadata and fields, including hashed run lineage and separate expected record.
                read=store.read(lid);assert canonical(read["fields"])==canonical(r["fields"])
                report={"lim_id":lid,**read}
                line=canonical(report)
                raw.write(line+"\n")
                human.write("LIM PROCESS OBSERVATION\n"+"\n".join(f"{k}: {canonical(v)}" for k,v in report.items() if k!="fields")+"\n")
                human.write("Fields:\n"+"\n".join(f"  {k}: {canonical(v)}" for k,v in sorted(read["fields"].items()))+"\n\n")
                conn.execute("INSERT OR IGNORE INTO states VALUES(?,?,?,?)",(r["scope"],r["method"],cluster,canonical(read["fields"])))
                # Fully normalized text baseline; same deduplication as vector DB.
                meta={k:v for k,v in report.items() if k!="fields"}
                conn.execute("INSERT INTO reports VALUES(?,?,?,?,?,?)",(lid,r["scope"],r["method"],cluster,read["observed_at"],canonical(meta)))
        build_text_combined=time.perf_counter()-t0
        text_conn=conn
        def verified_text(report):
            fp=h(["projection-v1",report["fields"]]).hex()
            lid=report["lim_id"]
            if lid.split(".")[3]!=fp:raise ValueError("state fingerprint mismatch")
            receipt=h(["receipt-v1",report["scope"],report["method"],report["observation_id"],
                       report["observed_at"],fp,report["source_sha256"],report["worker_run_hashes"],report["expectation"]]).hex()
            if receipt!=report["receipt_sha256"]:raise ValueError("receipt mismatch")
            return report
        def file_exact(lid):
            with rst.open() as f:
                # The exact ID appears in every report as its own JSON field.
                for line in f:
                    if '"lim_id":"'+lid+'"' in line:
                        return verified_text(json.loads(line))
            return None
        def indexed_text(lid):
            row=text_conn.execute("SELECT r.record,s.fields FROM reports r JOIN states s ON s.cluster=r.cluster WHERE r.lim_id=?",(lid,)).fetchone()
            if row:
                return verified_text({**json.loads(row[0]),"fields":json.loads(row[1])})
        def indexed_nearest(cluster):
            row=text_conn.execute("SELECT scope,method,fields FROM states WHERE cluster=?",(cluster,)).fetchone()
            q={canonical([k,v]) for k,v in json.loads(row[2]).items() if v is not None}
            if not q:return []
            similar=[]
            for cid,fields in text_conn.execute("SELECT cluster,fields FROM states WHERE scope=? AND method=?",row[:2]):
                c={canonical([k,v]) for k,v in json.loads(fields).items() if v is not None}
                match=len(q&c)
                if match:similar.append((cid,match/len(q|c)))
            return sorted(similar,key=lambda x:(-x[1],x[0]))[:10]
        def vector_partial(cluster):
            return [r["lim_id"] for r in store.lookup(cluster,limit=10000)]
        def indexed_partial(cluster):
            return [r[0] for r in text_conn.execute("SELECT lim_id FROM reports WHERE cluster=? ORDER BY at,rowid",(cluster,))]
        def file_partial(cluster):
            with rst.open() as f:
                out=[json.loads(line) for line in f if '"lim_id":"'+cluster+'.' in line]
            return [r["lim_id"] for r in sorted(out,key=lambda r:r["observed_at"])]
        def vector_nearest(cluster):
            return [(x["cluster"],x["similarity"]) for x in store.nearest(cluster,limit=10)]
        testids=rng.sample(ids,min(50,len(ids)))
        testclusters=rng.sample(sorted(set(cluster_ids)),min(40,len(set(cluster_ids))))
        # Byte-for-byte canonical fields + metadata for every sampled search and
        # exact ordered nearest result including tie breaks; no timing until parity.
        for lid in testids:
            expected=store.read(lid)
            assert canonical({"lim_id":lid,**expected})==canonical(indexed_text(lid))==canonical(file_exact(lid))
        for c in testclusters:
            assert vector_nearest(c)==indexed_nearest(c)
            assert vector_partial(c)==indexed_partial(c)==file_partial(c)
        parity=0
        if base_histories:
            for rows in base_histories:
                assert store.history(code(rows[0]["scope"],rows[0]["method"]))==assess_series(rows)
                parity+=1
        exact={};similar={};partial={}
        for label,fn in [("vector",store.read),("indexed_text",indexed_text),("text_file_scan",file_exact)]:
            exact[label]=timed(fn,testids*3)
        for label,fn in [("vector",vector_nearest),("indexed_text_scan",indexed_nearest)]:
            similar[label]=timed(fn,testclusters*3)
        for label,fn in [("vector",vector_partial),("indexed_text",indexed_partial),("text_file_scan",file_partial)]:
            partial[label]=timed(fn,testclusters*3)
        counts={"records":len(ids),"exact_clusters":len(set(cluster_ids)),
                "series":store.db.execute("SELECT COUNT(*) FROM series").fetchone()[0],
                "distinct_feature_tokens":store.db.execute("SELECT COUNT(*) FROM token").fetchone()[0]}
        conn.close();store.close()
        sizes={"vector_database":db.stat().st_size,"normalized_indexed_text_database":textdb.stat().st_size,
               "normalized_jsonl":rst.stat().st_size,"readable_text_reports":pretty.stat().st_size,
               "gzip_normalized_jsonl":len(gzip.compress(rst.read_bytes(),mtime=0)),
               "gzip_readable_text":len(gzip.compress(pretty.read_bytes(),mtime=0))}
        return {"dataset":name,**counts,"size_bytes":sizes,"exact_lookup":exact,"similar_clusters":similar,"partial_cluster_lookup":partial,
                "exact_parity":len(testids),"nearest_parity":len(testclusters),"history_parity":parity,
                "vector_ingest_seconds":round(build_vector,3),
                "text_export_and_index_seconds":round(build_text_combined,3)}


if __name__=="__main__":
    histories=[json.loads(line) for line in OBS.read_text().splitlines()]
    result={"methodology":"Synthetic data; warm-cache in-process medians and p95, identical normalized fields; no report prose reconstruction. Exact retrieval verifies identical fingerprints and receipts for all three methods. SQLite file sizes include indices; gzip is archival, not a random-access query engine. Expanded data deliberately repeats 1000 configurations. Timings are local and hardware-dependent.",
            "system":{"python":platform.python_version(),"sqlite":sqlite3.sqlite_version,"machine":platform.machine(),"logical_cpus":os.cpu_count()},
            "original_trace_jsonl_bytes":OBS.stat().st_size,
            "original_trace_jsonl_gzip_bytes":len(gzip.compress(OBS.read_bytes(),mtime=0)),
            "results":[run("500 exporter projections",(projection(r) for rows in histories for r in rows),histories),
                       run("10000 synthetic scaling projections",expanded(histories[0][0],10000))]}
    out=ROOT/"vector-evidence";out.mkdir(exist_ok=True)
    (out/"benchmark.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    print(json.dumps(result,indent=2))
