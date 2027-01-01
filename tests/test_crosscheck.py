import unittest
from eai_lim.crosscheck import SCHEMA, check
from eai_lim.observe import seal
from project_config import hash_json
from tests.test_observe import contract, stream


class Crosscheck(unittest.TestCase):
    def setUp(self):
        self.policy=dict(schema=SCHEMA,run="run",contract_sha256=hash_json(contract),
                         sources={n:dict(collector=n,role=r,origin=r) for n,r in
                                  (("a","action"),("b","display"),("c","display"))})

    def trial(self,*values):
        channels={}
        for key,value in zip("abc",values):
            s=dict(stream(value),run="run/"+key)
            channels[key]=dict(stream=s,receipt=seal(s))
        return check(contract,self.policy,channels)

    def test_loss(self):
        for full,partial,status in [("aba","aa","met"),("acba","aba","not_met")]:
            result=self.trial(full,partial,full)
            self.assertEqual(result["route"],status)
            self.assertEqual(result["recovered"],["b"])
            self.assertEqual(self.trial(full,partial,partial)["route"],"unknown")
            self.assertEqual(self.trial(full,partial)["route"],"unknown")

    def test_conflict(self):
        self.assertEqual(self.trial("aba","aca","aba")["reason"],"contradiction")
        self.assertEqual(self.trial("aba","aca","aca")["reason"],"contradiction")

    def test_shared(self):
        self.policy["sources"]["c"]["collector"]="b"
        self.assertEqual(self.trial("aba","aba","aba")["reason"],"shared_collector")
        self.policy["sources"]["c"]["collector"]="c"
        self.policy["sources"]["c"]["origin"]="action"
        self.assertEqual(self.trial("aba","aba","aba")["reason"],"shared_origin")

    def test_scope(self):
        self.policy["contract_sha256"]="bad"
        self.assertEqual(self.trial("aba","aba")["reason"],"contract_mismatch")

    def test_no_action(self):
        self.assertEqual(self.trial()["reason"],"action_unverified")
