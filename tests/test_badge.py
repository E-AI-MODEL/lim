from datetime import datetime, timezone
from pathlib import Path
import json
import unittest
from xml.etree import ElementTree
from project_signal import badge_svg


class Badge(unittest.TestCase):
    def setUp(self):
        self.root = Path(__file__).resolve().parents[1]
        self.report = json.loads((self.root/"project-evidence/multi-public-revisions.json").read_text())

    def test_asset(self):
        svg = badge_svg(self.report)
        self.assertEqual(svg,(self.root/"assets/lim-badge.svg").read_text())
        self.assertEqual(ElementTree.fromstring(svg).get("height"),"18")
        self.assertLessEqual(int(ElementTree.fromstring(svg).get("width")),84)
        self.assertIn("Δ 2/12",svg)
        self.assertIn("2/12 changed",svg)
        self.assertNotIn("workflow-ci",svg)

    def test_qualifiers(self):
        self.report["sources"][0]["status"]="baseline"
        self.assertIn("baseline",badge_svg(self.report))
        self.report["sources"][0]["timeline"][-1]["gap"]=True
        self.assertIn("incomplete",badge_svg(self.report))
        self.report["frequency"]="daily"
        self.assertIn("stale",badge_svg(self.report,as_of=datetime(2030,1,1,tzinfo=timezone.utc)))
