import copy
import unittest
from longitudinal import classify_history, capture, assess_series
from test_drift import trace

class History(unittest.TestCase):
    def test_patterns(self):
        for values, expected in [
            ("AAAAA","stable"), ("ABBBB","structural_drift"), ("AABBB","structural_drift"),
            ("ABCDE","progressive_drift"), ("AABCD","progressive_drift"),
            ("ABABA","instability"), ("ABCBA","instability"), ("ABBAA","temporary"),
            ("ABBBA","temporary"), ("ABBCD","progressive_drift"), ("AABBC","signal"),
            ("ABB","signal"), ("AB","signal"), ([1,2,None,2,2],"unknown")]:
            with self.subTest(values=values):
                self.assertEqual(classify_history(list(values)),expected)
    def samples(self):
        return [capture(trace(str(i),version=v),scope="mission:m",method="export-v1",
                        observation_id=str(i),observed_at=f"2027-01-01T00:0{i}:00Z")
                for i,v in enumerate("ABBBB")]
    def test_actual_scope(self):
        rows=self.samples()
        result=assess_series(rows)
        self.assertEqual(result["fields"]["worker/a"]["state"],"structural_drift")
        self.assertEqual(result["fields"]["worker/a"]["layer"],"observed_execution")
        self.assertEqual(result["fields"]["source/a"]["state"],"stable")
        self.assertEqual(result["alignment"],"unknown")
    def test_provenance(self):
        rows=self.samples()
        for field,value in [("scope","other"),("method","other"),("observation_id","0"),
                            ("observed_at","2027-01-01T00:00:00Z"),("trace_sha256","x")]:
            bad=copy.deepcopy(rows);bad[1][field]=value
            self.assertEqual(assess_series(bad)["status"],"incomparable")
    def test_duplicate_worker_not_confirmation(self):
        rows=self.samples()
        for i in range(1,5):
            rows[i]["trace"]["tasks"][0]["attempts"][0]["runId"]="0"
            rows[i]=capture(rows[i]["trace"],scope="mission:m",method="export-v1",
                            observation_id=str(i),observed_at=f"2027-01-01T00:0{i}:00Z")
        self.assertEqual(assess_series(rows)["fields"]["worker/a"]["state"],"unknown")
