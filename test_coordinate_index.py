import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from lim_vector import VectorStore,code
from coordinate_index import CoordinateIndex,IndexUnavailable
import test_lim_vector

class CoordinateTests(unittest.TestCase):
    def setUp(self):
        self.s=VectorStore()
        self.rows=test_lim_vector.VectorTests().make_rows()
        self.ids=[self.s.add_trace(r) for r in self.rows]
        self.cluster=self.ids[0].rsplit(".",1)[0]
        self.prefix=self.cluster.rsplit(".",1)[0]
    def tearDown(self):
        self.s.close()
    def test_exact_parity(self):
        c=CoordinateIndex(self.s,self.prefix)
        for cluster in {i.rsplit(".",1)[0] for i in self.ids}:
            for limit in [1,2,10]:
                for score in [0,.9,1]:
                    self.assertEqual(c.search(cluster,limit=limit,min_similarity=score)["results"],
                                     self.s.nearest(cluster,limit=limit,min_similarity=score))
    def test_required_coordinates(self):
        c=CoordinateIndex(self.s,self.prefix)
        r=c.search(self.cluster,required_fields=["worker/a"])
        self.assertEqual(len(r["results"]),1)
        self.assertEqual(r["results"][0]["cluster"],self.cluster)
        self.assertEqual(c.search(self.cluster,required_fields=["absent"])["status"],"unknown_required_field")
    def test_stale_and_bounds(self):
        c=CoordinateIndex(self.s,self.prefix)
        self.s.add_projection(scope="other",method="other",observation_id="x",observed_at="2027-01-01T10:00:00Z",fields={"a":1},source_sha="0"*64)
        with self.assertRaises(IndexUnavailable):c.search(self.cluster)
        with patch.object(CoordinateIndex,"MAX_STATES",1):
            with self.assertRaises(IndexUnavailable):CoordinateIndex(self.s,self.prefix)
        with patch.object(CoordinateIndex,"MAX_COORDINATES",1):
            with self.assertRaises(IndexUnavailable):CoordinateIndex(self.s,self.prefix)
    def test_stale_after_other_connection(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"store.sqlite"
            a=VectorStore(path);ids=[a.add_trace(r) for r in self.rows]
            cluster=ids[0].rsplit(".",1)[0];index=CoordinateIndex(a,cluster.rsplit(".",1)[0])
            b=VectorStore(path)
            b.add_projection(scope="other",method="other",observation_id="x",observed_at="2027-01-01T10:00:00Z",fields={"a":1},source_sha="0"*64)
            with self.assertRaises(IndexUnavailable):index.search(cluster)
            b.close();a.close()
    def test_scope_and_missing(self):
        s=self.s
        kw=dict(scope="new",method="new",source_sha="0"*64)
        a=s.add_projection(**kw,observation_id="a",observed_at="2027-01-01T00:00:00Z",fields={"a":None,"b":1})
        b=s.add_projection(**kw,observation_id="b",observed_at="2027-01-01T00:01:00Z",fields={"a":2,"b":1})
        ab=a.rsplit(".",1)[0];idx=CoordinateIndex(s,ab.rsplit(".",1)[0])
        self.assertEqual(idx.search(ab,required_fields=["a"])["results"],[])
        self.assertEqual(idx.search(ab)["results"],s.nearest(ab))
        with self.assertRaises(ValueError):idx.search(self.cluster)
