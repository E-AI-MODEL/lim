import json
from pathlib import Path
import unittest
from eai_lim.route import evaluate
from eai_lim.surface import assess


class Route(unittest.TestCase):
    def setUp(self):
        folder = Path(__file__).resolve().parents[1]/"research/controls"
        self.plan = json.loads((folder/"route.json").read_text())
        self.trace = json.loads((folder/"trace.json").read_text())

    def test_middle(self):
        self.assertEqual(evaluate(self.plan,self.trace)["route"],"met")
        for key in ("action","state"):
            step = self.trace["steps"][1]
            old = step[key]
            step[key] = "wrong"
            result = evaluate(self.plan,self.trace)
            self.assertEqual(result["route"],"not_met")
            self.assertEqual(result["mismatches"],[[2,key]])
            step[key] = old

    def test_unknown(self):
        for trace in [dict(self.trace,complete=False),dict(self.trace,id="other")]:
            self.assertEqual(evaluate(self.plan,trace)["route"],"unknown")
        self.trace["steps"][1]=None
        self.assertEqual(evaluate(self.plan,self.trace)["route"],"unknown")
        self.assertEqual(assess(dict(initial="a",changed="x",restored="a"))["summary"]["route_check"]["route"],"unknown")

    def test_boundaries(self):
        self.trace["steps"].pop()
        self.assertEqual(evaluate(self.plan,self.trace)["route"],"not_met")
        with self.assertRaises(ValueError):
            evaluate(dict(self.plan,steps=[]),self.trace)
