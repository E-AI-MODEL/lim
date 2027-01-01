import unittest
from eai_lim.observe import inspect, seal, SCHEMA

contract=dict(schema="lim-route-v1",id="v1",steps=[dict(action="select",state=v) for v in "aba"])


def stream(values="aba", kinds=None):
    kinds = kinds or ["selection"]*len(values)
    events = [dict(kind=k,state=v,seq=i) for i,(k,v) in enumerate(zip(kinds,values,strict=True),1)]
    return dict(schema=SCHEMA,id="v1",run="one",complete=True,events=events)


class Quality(unittest.TestCase):
    def test_loss(self):
        for i in range(3):
            s=stream()
            receipt=seal(s)
            del s["events"][i]
            r=inspect(contract,s,receipt)
            self.assertEqual((r["route"],r["first_difference"]),("unknown",i+1))

    def test_origin(self):
        s=stream()
        self.assertEqual(inspect(contract,s,None)["route"],"unknown")
        self.assertEqual(inspect(contract,s,seal(dict(s,run="other")))["reason"],"receipt_scope")
        s["complete"]=False
        self.assertFalse(inspect(contract,s,seal(s))["sufficient"])

    def test_order(self):
        s=stream()
        s["events"].reverse()
        self.assertEqual(inspect(contract,s,seal(s))["reason"],"sequence_gap")

    def test_path(self):
        for seq,expected in [("aba","met"),("aca","not_met"),("acba","not_met")]:
            s=stream(seq)
            self.assertEqual(inspect(contract,s,seal(s))["route"],expected)

    def test_boundaries(self):
        kinds=["selection","move","move","confirm","selection"]
        for values,state in [("acbba","met"),("acbca","unknown")]:
            s=stream(values,kinds)
            self.assertEqual(inspect(contract,s,seal(s))["route"],state)
        s=stream("aba",["selection","move","move"])
        self.assertEqual(inspect(contract,s,seal(s))["reason"],"unconfirmed_movement")

    def test_unobserved(self):
        for v in (None,"unresolved"):
            s=stream()
            if v is None:
                s["events"][1]["state"]=None
            else:
                s["events"][1]["kind"]=v
            self.assertFalse(inspect(contract,s,seal(s))["sufficient"])
