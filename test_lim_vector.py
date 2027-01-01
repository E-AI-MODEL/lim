import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from lim_vector import VectorStore,code,parse_code,canonical,h
from test_drift import trace
from longitudinal import capture,assess_series

class VectorTests(unittest.TestCase):
    def make_rows(self,values="ABBBB",mission="m",method="export-v1"):
        rows=[]
        for i,v in enumerate(values):
            t=trace(str(i),version=v)
            t["mission"]["id"]=mission
            rows.append(capture(t,scope="mission:"+mission,method=method,observation_id=str(i),
                                observed_at=f"2027-01-01T10:0{i}:00Z"))
        return rows
    def test_roundtrip_and_persistence(self):
        rows=self.make_rows()
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"store.db"
            s=VectorStore(path)
            ids=[s.add_trace(r) for r in rows]
            self.assertEqual(len(set(ids)),5)
            self.assertEqual(len({x.rsplit(".",1)[0] for x in ids}),2)
            s.close();s=VectorStore(path)
            prefix=code(rows[0]["scope"],rows[0]["method"])
            self.assertEqual([x["lim_id"] for x in s.lookup(prefix)],ids)
            self.assertEqual(s.lookup(ids[2])[0]["lim_id"],ids[2])
            self.assertEqual(len(s.lookup(ids[2].rsplit(".",1)[0])),4)
            self.assertEqual(s.history(prefix),assess_series(rows))
            self.assertEqual(s.read(ids[0])["observation_id"],rows[0]["observation_id"])
            first=s.lookup(prefix,limit=2); more=s.lookup(prefix,after=first[-1]["cursor"])
            self.assertEqual([r["lim_id"] for r in first+more],ids)
            s.close()
    def test_scope_method_and_nearest(self):
        s=VectorStore()
        a=self.make_rows();b=self.make_rows(mission="other")
        c=self.make_rows(method="different")
        ids=[s.add_trace(r) for r in a+b+c]
        found=s.nearest(ids[0].rsplit(".",1)[0])
        self.assertEqual(len(found),2)
        self.assertEqual(found[0]["similarity"],1)
        with patch("lim_vector.VECTOR_SCAN_LIMIT",0):
            self.assertEqual(s.nearest(ids[0].rsplit(".",1)[0]),found)
        self.assertTrue(all(x["cluster"].startswith(code(a[0]["scope"],a[0]["method"])) for x in found))
        self.assertEqual(len(s.lookup(code(a[0]["scope"],a[0]["method"]))),5)
        self.assertEqual(len(s.lookup(code(a[0]["scope"],a[0]["method"]).rsplit(".",1)[0])),10)
        self.assertEqual(s.nearest(ids[0].rsplit(".",1)[0],min_similarity=1),found[:1])
        s.close()
    def test_idempotent_and_conflicting(self):
        s=VectorStore();a=self.make_rows()
        id1=s.add_trace(a[0]);self.assertEqual(id1,s.add_trace(a[0]))
        b=copy.deepcopy(a[1]);b["observation_id"]="0"
        with self.assertRaises(ValueError):s.add_trace(b)
        b=copy.deepcopy(a[1]);b["trace_sha256"]="0"*64
        with self.assertRaises(ValueError):s.add_trace(b)
        b=copy.deepcopy(a[1]);b["scope"]="wrong"
        with self.assertRaises(ValueError):s.add_trace(b)
        self.assertEqual(len(s.lookup(id1)),1);s.close()
    def test_unknown_and_reused_run(self):
        s=VectorStore();rows=self.make_rows()
        for i,r in enumerate(rows):
            r["trace"]["tasks"][0]["attempts"][0]["runId"]="0"
            rows[i]=capture(r["trace"],scope=r["scope"],method=r["method"],observation_id=r["observation_id"],observed_at=r["observed_at"])
            s.add_trace(rows[i])
        result=s.history(code(rows[0]["scope"],rows[0]["method"]))
        self.assertEqual(result["fields"]["worker/a"]["state"],"unknown")
        self.assertEqual(result,assess_series(rows))
        s.close()
    def test_expectation_separation_and_tamper(self):
        s=VectorStore();rows=self.make_rows();first=s.add_trace(rows[0],expectation={"plan/a":"expected"})
        self.assertEqual(s.db.execute("SELECT expectation FROM observation").fetchone()[0],'{"plan/a":"expected"}')
        with self.assertRaises(ValueError):s.add_trace(rows[0],expectation={"plan/a":"changed"})
        self.assertEqual(s.history(first.rsplit(".",2)[0])["alignment"],"unknown")
        with self.assertRaises(ValueError):parse_code("LIM2.123")
        s.close()
    def test_corrupt_receipt_stops_history(self):
        s=VectorStore();rows=self.make_rows()
        ids=[s.add_trace(r) for r in rows]
        s.db.execute("UPDATE observation SET run_hashes='{}' WHERE id=1")
        with self.assertRaises(ValueError):s.read(ids[0])
        self.assertEqual(s.history(ids[0].rsplit(".",2)[0])["status"],"incomplete")
        s.close()
    def test_unknown_not_perfect_similarity(self):
        s=VectorStore();kw=dict(scope="generic",method="visible",source_sha="0"*64)
        a=s.add_projection(**kw,observation_id="a",observed_at="2027-01-01T00:00:00Z",fields={"a":None})
        self.assertEqual(s.nearest(a.rsplit(".",1)[0]),[])
        b=s.add_projection(**kw,observation_id="b",observed_at="2027-01-01T00:01:00Z",fields={"a":1,"b":None})
        c=s.add_projection(**kw,observation_id="c",observed_at="2027-01-01T00:02:00Z",fields={"a":1,"b":2})
        found=s.nearest(b.rsplit(".",1)[0])
        self.assertEqual([x["similarity"] for x in found],[1,0.5])
        s.close()
