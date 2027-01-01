from pathlib import Path
import tempfile
import unittest
from eai_lim.review import review, render
from eai_lim.surface import assess
from research.controls.align import alignment
from semantic_registry import CONTRACTS


class Controls(unittest.TestCase):
    def test_partial(self):
        for row in (dict(initial="a",restored="a"), dict(initial="",changed="b")):
            self.assertEqual(assess(row)["criteria"]["restore"],"unknown")

    def test_effect(self):
        row = dict(initial="a",changed="b",restored="a",internal_effect=True)
        self.assertEqual(assess(row)["summary"]["status"],"unknown")
        self.assertEqual(assess(dict(row,restored="b"))["criteria"]["restore"],"not_met")

    def test_review(self):
        case = dict(contract="teachable-machine-panel-v1",path="epochs",concept="training_epochs",
                    layer="visible",kind="positive_integer")
        result = review([case,dict(case,path="extra"),dict(case,path="other",concept="service_name")])
        self.assertEqual([r["status"] for r in result["rows"]],["same","proposal","blocked"])
        self.assertEqual(render(result).count("<select "),1)
        self.assertNotIn("extra",CONTRACTS[case["contract"]])
        for bad in ([case,case],[dict(case,path="<script>")],[dict(case,contract="missing")]):
            with self.assertRaises(ValueError):
                review(bad)

    def test_specific(self):
        for value, state in [("75","unknown"),("76","not_supported"),(None,"unknown")]:
            with tempfile.TemporaryDirectory() as d:
                r=alignment([dict(session="2027-01-01-image",values=["50",value,"50"])],Path(d))
                self.assertEqual(r["status"],state)
                self.assertEqual(next(x["reason"] for x in r["criteria"] if x["id"].endswith("-internal")),"source_not_configured")
