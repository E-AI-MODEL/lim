import unittest
from test_lim import sample
from drift import assess, classify


def trace(run, version="1", ids=()):
    t = sample(version, source="inline")
    t["mission"] = dict(id="m", executionPreference="local")
    task = t["tasks"][0]
    task["attempts"][0].update(runId=run,status="completed")
    task["evidenceAtomIds"] = list(ids)
    return t


class Drift(unittest.TestCase):
    def test_worker(self):
        a,b = trace("a"),trace("b","2")
        for follow,state in [(None,"signal"),(b,"signal"),(trace("c"),"reverted"),
                             (trace("c","2"),"repeated"),(trace("c","3"),"variable")]:
            self.assertEqual(assess(a,b,follow)["fields"]["worker/a"],state)

    def test_links(self):
        a,b = trace("a"),trace("b",ids=["x","y"])
        self.assertEqual(assess(a,b)["declared_changes"],["evidence/a"])
        self.assertEqual(assess(b,trace("c",ids=["y","x"]))["declared_changes"],[])
        del b["tasks"][0]["evidenceAtomIds"]
        self.assertEqual(assess(a,b)["fields"]["evidence/a"],"unknown")

    def test_scope(self):
        a,b = trace("a"),trace("b")
        b["mission"]["id"]="n"
        self.assertEqual(assess(a,b)["status"],"incomparable")
        a["eventsTruncated"]=True
        self.assertEqual(assess(a,a)["status"],"incomplete")
