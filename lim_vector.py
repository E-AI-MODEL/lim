"""LIM v2: dictionary-coded, indexed process observations. Python stdlib only.

The store is intended for non-personal, allowlisted process metadata. It is not
a privacy or authorization boundary, nor a replacement for source evidence.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import re
import sqlite3
import struct
from drift import snapshot
from longitudinal import classify_history, digest

VERSION = "LIM2"
VECTOR_SCAN_LIMIT = 4096
HEX = re.compile(r"[0-9a-f]+\Z")


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def h(value):
    return hashlib.sha256(canonical(value).encode()).digest()


def utc(value):
    dt = datetime.fromisoformat(value)
    if dt.utcoffset() is None:
        raise ValueError("timestamp needs timezone")
    return dt.astimezone(timezone.utc).isoformat(timespec="microseconds")


def label(value):
    if not isinstance(value, str) or not value or len(value) > 1024:
        raise ValueError("invalid scope, method, field or observation ID")
    return value


def code(scope, method, fingerprint=None, measurement=None):
    parts=[VERSION, h(["scope",label(scope)])[:16].hex(), h(["method",label(method)])[:16].hex()]
    if fingerprint is not None:
        if len(fingerprint)!=32: raise ValueError("invalid fingerprint")
        parts.append(fingerprint.hex())
    if measurement is not None:
        if fingerprint is None or len(measurement)!=16: raise ValueError("invalid measurement")
        parts.append(measurement.hex())
    return ".".join(parts)


def parse_code(value):
    parts = value.split(".")
    if parts[0]!=VERSION or not 2<=len(parts)<=5:
        raise ValueError("use a complete LIM2 segment prefix")
    lengths=(32,32,64,32)
    if any(len(x)!=n or not HEX.fullmatch(x) for x,n in zip(parts[1:],lengths)):
        raise ValueError("malformed LIM2 code")
    return tuple(bytes.fromhex(x) for x in parts[1:])


def encode_ids(ids):
    """Fixed uint32 tokens: fast, portable and independent of host endianness."""
    return struct.pack("<"+"I"*len(ids), *ids)


def decode_ids(raw):
    if len(raw)%4: raise ValueError("corrupt token vector")
    return struct.unpack("<"+"I"*(len(raw)//4),raw)


SCHEMA="""
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS series (
 id INTEGER PRIMARY KEY, scope TEXT NOT NULL, method TEXT NOT NULL,
 scope_id BLOB NOT NULL, method_id BLOB NOT NULL,
 UNIQUE(scope_id,method_id), UNIQUE(scope,method)
);
CREATE TABLE IF NOT EXISTS token (
 id INTEGER PRIMARY KEY, field TEXT NOT NULL, value TEXT NOT NULL,
 UNIQUE(field,value)
);
CREATE TABLE IF NOT EXISTS state (
 id INTEGER PRIMARY KEY, series_id INTEGER NOT NULL REFERENCES series(id),
 fingerprint BLOB NOT NULL, vector BLOB NOT NULL, known_count INTEGER NOT NULL,
 UNIQUE(series_id,fingerprint)
);
CREATE TABLE IF NOT EXISTS posting (
 token_id INTEGER NOT NULL REFERENCES token(id), state_id INTEGER NOT NULL REFERENCES state(id),
 PRIMARY KEY(token_id,state_id)
) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS posting_by_state ON posting(state_id);
CREATE TABLE IF NOT EXISTS observation (
 id INTEGER PRIMARY KEY, series_id INTEGER NOT NULL REFERENCES series(id),
 state_id INTEGER NOT NULL REFERENCES state(id), observation_id TEXT NOT NULL,
 measured_at TEXT NOT NULL, measurement BLOB NOT NULL UNIQUE,
 source_sha BLOB NOT NULL, run_hashes TEXT NOT NULL,
 expectation TEXT NOT NULL, receipt BLOB NOT NULL,
 UNIQUE(series_id,observation_id)
);
CREATE INDEX IF NOT EXISTS obs_time ON observation(series_id,measured_at,id);
CREATE INDEX IF NOT EXISTS obs_state_time ON observation(state_id,measured_at,id);
"""


class VectorStore:
    def __init__(self,path=":memory:"):
        self.db=sqlite3.connect(path)
        self.db.executescript(SCHEMA)

    def close(self):
        self.db.close()

    def _series(self,scope,method):
        sc,me=h(["scope",label(scope)])[:16],h(["method",label(method)])[:16]
        self.db.execute("INSERT OR IGNORE INTO series(scope,method,scope_id,method_id) VALUES(?,?,?,?)",(scope,method,sc,me))
        row=self.db.execute("SELECT id,scope,method FROM series WHERE scope_id=? AND method_id=?",(sc,me)).fetchone()
        if row[1:]!=(scope,method):
            raise ValueError("series identifier collision")
        return row[0]

    def _tokens(self,fields):
        ids=[];known=[]
        for key,value in sorted(fields.items()):
            val=canonical(value)
            self.db.execute("INSERT OR IGNORE INTO token(field,value) VALUES(?,?)",(label(key),val))
            token=self.db.execute("SELECT id FROM token WHERE field=? AND value=?",(key,val)).fetchone()[0]
            ids.append(token)
            if value is not None: known.append(token)
        return ids,known

    def _decode(self,raw):
        ids=decode_ids(raw);result={}
        for i in range(0,len(ids),500):
            chunk=ids[i:i+500]
            for key,val in self.db.execute("SELECT field,value FROM token WHERE id IN ("+",".join("?"*len(chunk))+")",chunk):
                if key in result: raise ValueError("duplicate vector field")
                result[key]=json.loads(val)
        if len(result)!=len(ids):raise ValueError("missing vector token")
        return result

    def add_trace(self,envelope,*,expectation=None):
        trace=envelope["trace"]
        if envelope["trace_sha256"]!=digest(trace):
            raise ValueError("source digest mismatch")
        try:
            fields,runs=snapshot(trace)
        except (KeyError,TypeError,AttributeError) as e:
            raise ValueError("invalid trace") from e
        # The mission identity is part of the comparable scope, not user data.
        if envelope["scope"] != "mission:"+trace["mission"]["id"]:
            raise ValueError("trace scope does not match mission identity")
        return self.add_projection(scope=envelope["scope"],method=envelope["method"],
            observation_id=envelope["observation_id"],observed_at=envelope["observed_at"],
            fields=fields,source_sha=envelope["trace_sha256"],worker_runs=runs,expectation=expectation)

    def add_projection(self,*,scope,method,observation_id,observed_at,fields,source_sha,
                       worker_runs=None,expectation=None):
        """For an already verified non-personal projection. Caller owns provenance."""
        label(observation_id)
        stamp=utc(observed_at)
        if not isinstance(fields,dict) or not fields:raise ValueError("empty projection")
        for key in fields: label(key)
        if not isinstance(source_sha,str) or len(source_sha)!=64 or not HEX.fullmatch(source_sha):
            raise ValueError("invalid SHA-256")
        if expectation is not None and not isinstance(expectation,dict):
            raise ValueError("expectation must be a separate field map")
        if worker_runs is not None and set(worker_runs)-set(k for k in fields if k.startswith("worker/")):
            raise ValueError("run receipt outside worker fields")
        worker_runs=worker_runs or {}
        # Hash run identifiers for equality/reuse detection; do not retain raw names.
        runs={k:sorted(h(["run",scope,method,v]).hex() for v in set(values) if isinstance(v,str) and v)
              for k,values in worker_runs.items()}
        for k,values in worker_runs.items():
            if any(not isinstance(v,str) or not v for v in values):raise ValueError("invalid run ID")
        expect=canonical(expectation)
        fingerprint=h(["projection-v1",fields])
        measurement=h(["measurement",scope,method,observation_id])[:16]
        receipt=h(["receipt-v1",scope,method,observation_id,stamp,fingerprint.hex(),source_sha,runs,expectation])
        with self.db:
            sid=self._series(scope,method)
            old=self.db.execute("SELECT receipt FROM observation WHERE series_id=? AND observation_id=?",(sid,observation_id)).fetchone()
            if old:
                if old[0]!=receipt:raise ValueError("conflicting observation ID")
                return code(scope,method,fingerprint,measurement)
            row=self.db.execute("SELECT id,vector FROM state WHERE series_id=? AND fingerprint=?",(sid,fingerprint)).fetchone()
            if row:
                st=row[0]
                if canonical(self._decode(row[1]))!=canonical(fields):raise ValueError("state fingerprint collision")
            else:
                ids,known=self._tokens(fields)
                st=self.db.execute("INSERT INTO state(series_id,fingerprint,vector,known_count) VALUES(?,?,?,?)",
                                   (sid,fingerprint,encode_ids(ids),len(known))).lastrowid
                self.db.executemany("INSERT INTO posting(token_id,state_id) VALUES(?,?)",[(i,st) for i in known])
            self.db.execute("INSERT INTO observation(series_id,state_id,observation_id,measured_at,measurement,source_sha,run_hashes,expectation,receipt) VALUES(?,?,?,?,?,?,?,?,?)",
                            (sid,st,observation_id,stamp,measurement,bytes.fromhex(source_sha),canonical(runs),expect,receipt))
        return code(scope,method,fingerprint,measurement)

    def lookup(self,prefix,*,limit=100,after=None):
        """Full segment prefix lookup, ordered by observation time then insertion ID."""
        vals=parse_code(prefix)
        if not isinstance(limit,int) or not 1<=limit<=10000:raise ValueError("invalid limit")
        if len(vals)>=3:
            state=self.db.execute("SELECT st.id,s.scope,s.method FROM state st JOIN series s ON s.id=st.series_id WHERE s.scope_id=? AND s.method_id=? AND st.fingerprint=?",vals[:3]).fetchone()
            if state is None:return []
            st,sc,me=state;cluster_code=code(sc,me,vals[2])
            conditions=["state_id=?"]; params=[st]
            if len(vals)==4:conditions.append("measurement=?");params.append(vals[3])
            if after is not None:conditions.append("(measured_at,id)>(?,?)");params.extend(after)
            query="SELECT measurement,observation_id,measured_at,source_sha,receipt,id FROM observation WHERE "+" AND ".join(conditions)+" ORDER BY measured_at,id LIMIT ?"
            return [{"lim_id":cluster_code+"."+mi.hex(),"observation_id":oi,"at":at,"source_sha256":src.hex(),"receipt_sha256":rec.hex(),"cursor":[at,oid]}
                    for mi,oi,at,src,rec,oid in self.db.execute(query,(*params,limit))]
        conditions=["s.scope_id=?"]
        for col in ("s.method_id","st.fingerprint","o.measurement")[:len(vals)-1]:
            conditions.append(col+"=?")
        params=list(vals)
        if after is not None:
            conditions.append("(o.measured_at,o.id)>(?,?)");params.extend(after)
        if not isinstance(limit,int) or not 1<=limit<=10000:raise ValueError("invalid limit")
        query="SELECT s.scope,s.method,st.fingerprint,o.measurement,o.observation_id,o.measured_at,o.source_sha,o.receipt,o.id FROM observation o JOIN state st ON st.id=o.state_id JOIN series s ON s.id=o.series_id WHERE "+" AND ".join(conditions)+" ORDER BY o.measured_at,o.id LIMIT ?"
        return [{"lim_id":code(sc,me,fp,mi),"observation_id":oi,"at":at,"source_sha256":src.hex(),"receipt_sha256":rec.hex(),"cursor":[at,oid]}
                for sc,me,fp,mi,oi,at,src,rec,oid in self.db.execute(query,(*params,limit))]

    def read(self,lim_id):
        """Read an entire projected observation and verify both stored hashes."""
        vals=parse_code(lim_id)
        if len(vals)!=4:raise ValueError("read needs a complete measurement code")
        row=self.db.execute("""SELECT s.scope,s.method,st.vector,st.fingerprint,o.observation_id,
            o.measured_at,o.source_sha,o.run_hashes,o.expectation,o.receipt FROM observation o
            JOIN state st ON st.id=o.state_id JOIN series s ON s.id=o.series_id
            WHERE s.scope_id=? AND s.method_id=? AND st.fingerprint=? AND o.measurement=?""",vals).fetchone()
        if row is None:return None
        sc,me,vector,fp,oi,at,source,runs,expect,receipt=row
        fields=self._decode(vector);runs=json.loads(runs);expect=json.loads(expect)
        if fp!=h(["projection-v1",fields]):raise ValueError("corrupt state fingerprint")
        if receipt!=h(["receipt-v1",sc,me,oi,at,fp.hex(),source.hex(),runs,expect]):
            raise ValueError("corrupt observation receipt")
        return {"scope":sc,"method":me,"observation_id":oi,"observed_at":at,
                "fields":fields,"source_sha256":source.hex(),"worker_run_hashes":runs,
                "expectation":expect,"receipt_sha256":receipt.hex()}

    def nearest(self,prefix,*,min_similarity=0.0,limit=10):
        """Rank related exact-state clusters by known-feature Jaccard.
        Unknowns never contribute matches. Zero-overlap states are not returned.
        The input must identify one exact cluster, not a series alone.
        """
        vals=parse_code(prefix)
        if len(vals)!=3:raise ValueError("nearest needs an exact cluster code")
        if not 0<=min_similarity<=1 or not 1<=limit<=10000:raise ValueError("invalid search bounds")
        row=self.db.execute("SELECT st.id,series_id,known_count,s.scope,s.method,LENGTH(st.vector)/4 FROM state st JOIN series s ON s.id=st.series_id WHERE s.scope_id=? AND s.method_id=? AND st.fingerprint=?",vals).fetchone()
        if not row:return []
        st,sid,n,sc,me,total=row
        if not n:return []
        # For a bounded series, a compact-vector scan is cheaper than thousands
        # of posting-list joins when many features are common. Larger series use
        # the inverted index. Both paths calculate the same exact Jaccard score.
        state_count=self.db.execute("SELECT COUNT(*) FROM state WHERE series_id=?",(sid,)).fetchone()[0]
        if state_count<=VECTOR_SCAN_LIMIT:
            query_tokens={row[0] for row in self.db.execute("SELECT token_id FROM posting WHERE state_id=?",(st,))}
            candidate_rows=((cid,fp,m,len(query_tokens.intersection(decode_ids(raw))),len(raw)//4)
                for cid,fp,m,raw in self.db.execute("SELECT id,fingerprint,known_count,vector FROM state WHERE series_id=?",(sid,)))
        else:
            query="""SELECT c.id,c.fingerprint,c.known_count,COUNT(*) AS shared,LENGTH(c.vector)/4
               FROM posting p JOIN posting q ON q.token_id=p.token_id
               JOIN state c ON c.id=q.state_id
               WHERE p.state_id=? AND c.series_id=? GROUP BY c.id"""
            candidate_rows=self.db.execute(query,(st,sid))
        matches=[]
        cluster_prefix=code(sc,me)+"."
        for cid,fp,m,shared,candidate_total in candidate_rows:
            if not shared:continue
            score=shared/(n+m-shared)
            if score>=min_similarity:
                matches.append({"cluster":cluster_prefix+fp.hex(),"similarity":score,"shared_known":shared,"query_known":n,"candidate_known":m,"query_fields":total,"candidate_fields":candidate_total})
        return sorted(matches,key=lambda x:(-x["similarity"],x["cluster"]))[:limit]

    def history(self,prefix):
        """Recover all comparable observations and classify field-wise drift.
        Separate expected vectors are preserved for later explicit alignment.
        """
        vals=parse_code(prefix)
        if len(vals)!=2:raise ValueError("history needs a system+method prefix")
        rows=self.db.execute("""SELECT st.vector,o.run_hashes,o.measured_at,st.fingerprint,s.scope,s.method,o.observation_id,o.source_sha,o.expectation,o.receipt FROM observation o
         JOIN state st ON st.id=o.state_id JOIN series s ON s.id=o.series_id
         WHERE s.scope_id=? AND s.method_id=? ORDER BY o.measured_at,o.id""",vals).fetchall()
        if not rows:return {"status":"unknown","observations":0}
        if len({row[2] for row in rows})!=len(rows):return {"status":"incomparable","reason":"duplicate time"}
        vectors=[self._decode(row[0]) for row in rows]
        if any(h(["projection-v1",v])!=row[3] for v,row in zip(vectors,rows,strict=True)):
            return {"status":"incomplete","reason":"corrupt state"}
        if any(v.keys()!=vectors[0].keys() for v in vectors):
            return {"status":"incomparable","reason":"different field set"}
        runs=[json.loads(row[1]) for row in rows]
        for row,run in zip(rows,runs,strict=True):
            _,_,at,fp,sc,me,oi,src,expect,receipt=row
            if h(["receipt-v1",sc,me,oi,at,fp.hex(),src.hex(),run,json.loads(expect)])!=receipt:
                return {"status":"incomplete","reason":"corrupt observation receipt"}
        output={}
        for key in sorted(vectors[0]):
            values=[v[key] for v in vectors]
            if key.startswith("worker/"):
                seen=set()
                for i,r in enumerate(runs):
                    current=set(r.get(key,[]))
                    if not current or seen.intersection(current):values[i]=None
                    seen.update(current)
            output[key]={"state":classify_history(values),
                         "layer":"observed_execution" if key.startswith("worker/") else "declared_configuration",
                         "observed":sum(v is not None for v in values)}
        return {"status":"observed","observations":len(rows),"fields":output,"alignment":"unknown"}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db",required=True)
    parser.add_argument("command",choices=["ingest","lookup","read","nearest","history"])
    parser.add_argument("code",nargs="?")
    parser.add_argument("--limit",type=int,default=100)
    args=parser.parse_args()
    store=VectorStore(args.db)
    try:
        if args.command=="ingest":
            import sys
            for line in sys.stdin:
                entry=json.loads(line)
                for record in entry if isinstance(entry,list) else [entry]:
                    print(store.add_trace(record))
        elif args.code is None:parser.error("LIM code required")
        elif args.command=="lookup":print(json.dumps(store.lookup(args.code,limit=args.limit),indent=2))
        elif args.command=="read":print(json.dumps(store.read(args.code),indent=2))
        elif args.command=="nearest":print(json.dumps(store.nearest(args.code,limit=args.limit),indent=2))
        else:print(json.dumps(store.history(args.code),indent=2))
    finally:store.close()


if __name__=="__main__":main()
