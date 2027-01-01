"""Optional, bounded one-hot coordinate index over an existing LIM2 series.

It preserves exact Jaccard by default. Explicit required fields refine a query;
they are not global importance weights or an alignment verdict.
"""
from dataclasses import dataclass
import heapq
import sys
from lim_vector import code,decode_ids,parse_code


class IndexUnavailable(ValueError):
    """No safely comparable or bounded cached index available."""


@dataclass(frozen=True,slots=True)
class Point:
    mask:int
    known:int
    fields:int


class CoordinateIndex:
    MAX_STATES=4096
    MAX_COORDINATES=16384

    def __init__(self,store,series_prefix):
        vals=parse_code(series_prefix)
        if len(vals)!=2:raise ValueError("use system+method prefix")
        self.store=store;self.series_prefix=series_prefix
        self.version=self._version()
        series=store.db.execute("SELECT id,scope,method FROM series WHERE scope_id=? AND method_id=?",vals).fetchone()
        if not series:raise IndexUnavailable("unknown series")
        sid,sc,me=series
        rows=store.db.execute("SELECT fingerprint,vector,known_count FROM state WHERE series_id=? LIMIT ?",(sid,self.MAX_STATES+1)).fetchall()
        if len(rows)>self.MAX_STATES:raise IndexUnavailable("series exceeds coordinate cache bound")
        raw_ids=set()
        for _,raw,_ in rows:
            raw_ids.update(decode_ids(raw))
            if len(raw_ids)>self.MAX_COORDINATES:raise IndexUnavailable("too many field tokens")
        self.field_masks={};coords={}
        # Only known values get a coordinate; unknowns contribute no positive evidence.
        ordered_ids=sorted(raw_ids)
        for start in range(0,len(ordered_ids),500):
            chunk=tuple(ordered_ids[start:start+500])
            for token,field,value in store.db.execute("SELECT id,field,value FROM token WHERE id IN ("+",".join("?"*len(chunk))+")",chunk):
                if value=="null":coords[token]=0;continue
                bit=1<<len(coords)
                coords[token]=bit
                self.field_masks[field]=self.field_masks.get(field,0)|bit
        if set(coords)!=raw_ids:raise IndexUnavailable("missing vector token")
        self.points={}
        prefix=code(sc,me)+"."
        for fp,raw,known in rows:
            mask=0;tokens=decode_ids(raw)
            for tok in tokens:mask|=coords[tok]
            if mask.bit_count()!=known:raise IndexUnavailable("inconsistent point")
            self.points[prefix+fp.hex()]=Point(mask,known,len(tokens))
        if self._version()!=self.version:raise IndexUnavailable("series changed while building index")

    def _version(self):
        return (self.store.db.total_changes,self.store.db.execute("PRAGMA data_version").fetchone()[0])

    def search(self,cluster,*,required_fields=(),min_similarity=0.0,limit=10):
        if self._version()!=self.version:raise IndexUnavailable("stale coordinate cache; rebuild")
        if not 0<=min_similarity<=1 or not 1<=limit<=10000:raise ValueError("invalid query bounds")
        if not cluster.startswith(self.series_prefix+".") or len(parse_code(cluster))!=3:
            raise ValueError("cluster outside indexed scope")
        query=self.points.get(cluster)
        if query is None:raise IndexUnavailable("unknown cluster")
        if not isinstance(required_fields,(tuple,list)) or any(not isinstance(f,str) or not f for f in required_fields):
            raise ValueError("required fields must be explicit field names")
        required=0
        for field in set(required_fields):
            positive=query.mask & self.field_masks.get(field,0)
            if positive.bit_count()!=1:
                return {"status":"unknown_required_field","results":[],"required_fields":sorted(set(required_fields))}
            required|=positive
        if not query.known:return {"status":"no_known_fields","results":[],"required_fields":[]}
        def candidates():
            for cid,p in self.points.items():
                if p.mask & required != required:continue
                shared=(p.mask & query.mask).bit_count()
                if not shared:continue
                score=shared/(p.known+query.known-shared)
                if score>=min_similarity:
                    yield (-score,cid,shared,p.known,p.fields)
        results=[{"cluster":cid,"similarity":-score,"shared_known":shared,"query_known":query.known,
                  "candidate_known":known,"query_fields":query.fields,"candidate_fields":fields}
                 for score,cid,shared,known,fields in heapq.nsmallest(limit,candidates())]
        return {"status":"observed","results":results,"required_fields":sorted(set(required_fields))}

    def footprint(self):
        """Approximate Python retained shallow structures, no database or allocator overhead."""
        return (sys.getsizeof(self.points)+sys.getsizeof(self.field_masks)+
                sum(sys.getsizeof(k)+sys.getsizeof(v)+sys.getsizeof(v.mask) for k,v in self.points.items())+
                sum(sys.getsizeof(k)+sys.getsizeof(v) for k,v in self.field_masks.items()))



def exact_fallback(store,cluster,*,required_fields=(),min_similarity=0.0,limit=10):
    """Bound-independent packed state scan, applying required fields before top-k."""
    vals=parse_code(cluster)
    if len(vals)!=3 or not 0<=min_similarity<=1 or not 1<=limit<=10000:raise ValueError("invalid fallback query")
    if not isinstance(required_fields,(tuple,list)) or any(not isinstance(f,str) or not f for f in required_fields):raise ValueError("required fields must be explicit field names")
    row=store.db.execute("""SELECT st.id,series_id,known_count,s.scope,s.method,LENGTH(st.vector)/4
            FROM state st JOIN series s ON s.id=st.series_id
            WHERE s.scope_id=? AND s.method_id=? AND st.fingerprint=?""",vals).fetchone()
    if not row:raise IndexUnavailable("unknown cluster")
    state,sid,n,scope,method,fields=row
    tokens=dict(store.db.execute("""SELECT t.field,t.id FROM posting p JOIN token t ON t.id=p.token_id WHERE p.state_id=?""",(state,)))
    if len(tokens)!=n:raise IndexUnavailable("inconsistent query state")
    fields_required=sorted(set(required_fields))
    if any(f not in tokens for f in fields_required):return {"status":"unknown_required_field","results":[],"required_fields":fields_required}
    if not n:return {"status":"no_known_fields","results":[],"required_fields":[]}
    required={tokens[f] for f in fields_required};known=set(tokens.values());prefix=code(scope,method)+"."
    def candidates():
        for fp,raw,candidate_known in store.db.execute("SELECT fingerprint,vector,known_count FROM state WHERE series_id=?",(sid,)):
            all_ids=set(decode_ids(raw))
            if not required<=all_ids:continue
            shared=len(known & all_ids)
            if not shared:continue
            score=shared/(n+candidate_known-shared)
            if score>=min_similarity:yield (-score,prefix+fp.hex(),shared,candidate_known,len(all_ids))
    results=[{"cluster":cid,"similarity":-score,"shared_known":shared,"query_known":n,"candidate_known":m,"query_fields":fields,"candidate_fields":total} for score,cid,shared,m,total in heapq.nsmallest(limit,candidates())]
    return {"status":"observed","results":results,"required_fields":fields_required}

def main():
    """Batch query entrypoint; one index build per comparable series."""
    import argparse,json
    from lim_vector import VectorStore
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db",required=True)
    parser.add_argument("--series",required=True,help="complete system+method LIM2 prefix")
    args=parser.parse_args()
    store=VectorStore(args.db)
    try:
        try:index=CoordinateIndex(store,args.series)
        except IndexUnavailable as e:
            if str(e) not in ("series exceeds coordinate cache bound","too many field tokens"):parser.exit(2,f"Unavailable: {e}\n")
            index=None
        for line in sys.stdin:
            try:
                payload=json.loads(line)
                cluster=payload["cluster"]
                if not cluster.startswith(args.series+"."):raise ValueError("cluster outside indexed scope")
                query=index.search if index is not None else lambda c,**kw:exact_fallback(store,c,**kw)
                result=query(cluster,required_fields=payload.get("required_fields",[]),min_similarity=payload.get("min_similarity",0.0),limit=payload.get("limit",10))
                result["search_path"]="coordinate-cache" if index is not None else "packed-exact-fallback"
            except (KeyError,ValueError,TypeError) as e:
                result={"status":"invalid_or_unavailable","message":str(e),"results":[]}
            print(json.dumps(result,sort_keys=True))
    finally:store.close()


if __name__=="__main__":main()
