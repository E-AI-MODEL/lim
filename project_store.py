"""Private, append-only project observation ledger; deterministic replay into LIM2."""
from datetime import datetime,timezone
import json
import os
from pathlib import Path
import tempfile
from lim_vector import VectorStore,canonical
from project_config import hash_json,field_key,typed,parse,MAX_CONFIG

MAX_RECORDS=10_000
MAX_LEDGER=100_000_000
ZERO="0"*64
SCHEMA="lim-project-observation-v1"

def now():return datetime.now(timezone.utc).isoformat(timespec="microseconds")

def capture_record(config,config_sha,adapter,capture,fields,stamp=None):
    observed=stamp or now()
    expected={field_key(f):f["type"] for f in config["registry"]["fields"]}
    if set(fields)!=set(expected) or any(v is not None and typed(v,expected[k])!=v for k,v in fields.items()):
        raise ValueError("empty or invalid projected source fields")
    if len(canonical(fields).encode())>MAX_CONFIG:raise ValueError("projected field size limit")
    data={"schema":SCHEMA,"config_sha256":config_sha,"scope":"project:"+config["project"],
          "method":"lim-project-v1:"+adapter.version+":"+config_sha,
          "source_sha256":capture.source_sha256,"source_revision":capture.revision,"source":capture.origin,
          "evidence_kind":capture.evidence_kind,"observed_at":observed,"fields":fields}
    data["observation_id"]=hash_json(data)
    return data

def verify_ledger(path,config_sha):
    path=Path(path);previous=ZERO;rows=[]
    if not path.exists():return rows
    if path.is_symlink() or path.stat().st_size>MAX_LEDGER:raise ValueError("invalid or oversized project ledger")
    with path.open("rb") as f:
        for line in f:
            if len(line)>MAX_CONFIG*2:raise ValueError("oversized observation")
            r=parse(line)
            if set(r)!={"schema","config_sha256","scope","method","source_sha256","source_revision","source","evidence_kind","observed_at","fields","observation_id","prev","record_sha256"} or r["schema"]!=SCHEMA or r["config_sha256"]!=config_sha or r["prev"]!=previous:raise ValueError("ledger configuration/chain mismatch")
            if r["record_sha256"]!=hash_json({k:v for k,v in r.items() if k!="record_sha256"}):raise ValueError("ledger digest mismatch")
            if r["observation_id"]!=hash_json({k:v for k,v in r.items() if k not in ("observation_id","prev","record_sha256")}):raise ValueError("observation digest mismatch")
            stamp=datetime.fromisoformat(r["observed_at"])
            if stamp.utcoffset() is None or (rows and stamp<=datetime.fromisoformat(rows[-1]["observed_at"])):raise ValueError("non-increasing capture time")
            if rows and (r["scope"],r["method"],r["source"],r["evidence_kind"],set(r["fields"]))!=(rows[0]["scope"],rows[0]["method"],rows[0]["source"],rows[0]["evidence_kind"],set(rows[0]["fields"])):raise ValueError("incomparable project observation")
            rows.append(r);previous=r["record_sha256"]
            if len(rows)>MAX_RECORDS:raise ValueError("project ledger record cap")
    return rows

def acquire(lock):
    try:fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    except FileExistsError as exc:
        raise ValueError("ledger is locked by another run; if no LIM run is active, remove "+str(lock)) from exc
    os.close(fd)

def append(path,config_sha,new):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    lock=path.with_suffix(path.suffix+".lock")
    acquire(lock);tmp=None
    try:
        rows=verify_ledger(path,config_sha)
        if rows and datetime.fromisoformat(new["observed_at"])<=datetime.fromisoformat(rows[-1]["observed_at"]):raise ValueError("capture must follow previous observation")
        if len(rows)>=MAX_RECORDS:raise ValueError("project ledger cap")
        data={**new,"prev":rows[-1]["record_sha256"] if rows else ZERO}
        data["record_sha256"]=hash_json(data)
        with tempfile.NamedTemporaryFile(dir=path.parent,delete=False,mode="w",encoding="utf-8") as out:
            tmp=Path(out.name)
            for r in rows+[data]:out.write(canonical(r)+"\n")
        if tmp.stat().st_size>MAX_LEDGER:raise ValueError("ledger byte cap")
        verify_ledger(tmp,config_sha)
        os.replace(tmp,path);tmp=None
        return data
    finally:
        if tmp is not None:tmp.unlink(missing_ok=True)
        lock.unlink(missing_ok=True)

def replay(rows,db=":memory:"):
    s=VectorStore(db);codes=[]
    try:
        for r in rows:
            code=s.add_projection(scope=r["scope"],method=r["method"],observation_id=r["observation_id"],
                observed_at=r["observed_at"],fields=r["fields"],source_sha=r["source_sha256"])
            if s.read(code)["fields"]!=r["fields"]:raise ValueError("vector round-trip failed")
            codes.append(code)
        if s.db.execute("SELECT COUNT(*) FROM observation").fetchone()[0]!=len(rows) or s.db.execute("PRAGMA integrity_check").fetchone()[0]!="ok":raise ValueError("index integrity/count mismatch")
        return codes
    finally:s.close()
