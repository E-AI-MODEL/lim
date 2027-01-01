"""100k+ local controlled records; never publish this synthetic archive."""
import argparse
import json
from pathlib import Path
import tempfile
import time
import resource
from ingestion import Archive,record

TEST={"id":"fixtures","kind":"synthetic-test","repo":"example/fixture","contract":"fixture-v1","evidence_kind":"synthetic_test"}

def rows(n):
    for i in range(n):
        cluster=i%1000
        yield record(TEST,revision="a"*40,locator=f"test/{i}",document_key=f"test-{i}",raw_sha=f"{i:064x}",
            fields={"declared/runtime/action":f"node{cluster%10}","declared/entrypoint/action":f"dist/index{cluster//10}.js"},
            observed_at="2027-01-01T10:00:00Z")

def run(n,base):
    with tempfile.TemporaryDirectory(dir=base) as temp:
        path=Path(temp)
        archive=Archive(path/"archive",{"fixtures":TEST})
        t=time.perf_counter();write=archive.append(rows(n));write_s=time.perf_counter()-t
        t=time.perf_counter();verified=sum(1 for _ in archive.records());verify_s=time.perf_counter()-t
        t=time.perf_counter();replayed=archive.rebuild(path/"index.sqlite");index_s=time.perf_counter()-t
        t=time.perf_counter();duplicate=archive.append(rows(n));duplicate_s=time.perf_counter()-t
        bytes_archive=sum(p.stat().st_size for p in (path/"archive").rglob("*") if p.is_file())
        assert write["added"]==verified==replayed==duplicate["duplicates"]==n and duplicate["added"]==0
        return {"source":"synthetic-test; no actual observations", "records":n,"shards":write["new_shards"],
                "archive_bytes":bytes_archive,"vector_db_bytes":(path/"index.sqlite").stat().st_size,
                "append_seconds":round(write_s,3),"verify_seconds":round(verify_s,3),"index_seconds":round(index_s,3),
                "duplicate_replay_seconds":round(duplicate_s,3),
                "append_records_per_second":round(n/write_s),"index_records_per_second":round(n/index_s),
                "verified":verified,"replayed":replayed,"duplicates_rejected":duplicate["duplicates"],
                "max_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--count",type=int,default=100000);p.add_argument("--scratch",required=True)
    args=p.parse_args()
    if not 1<=args.count<=1000000:p.error("bounded synthetic scale only")
    result=run(args.count,args.scratch)
    out=Path(__file__).parent/"ingestion-evidence";out.mkdir(exist_ok=True)
    (out/"scale.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    print(json.dumps(result,indent=2))
