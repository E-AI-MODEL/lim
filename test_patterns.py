import unittest
from patterns import pattern, missions, observe
from test_drift import trace


class Patterns(unittest.TestCase):
    def test_examples(self):
        for seq, expected in zip(["AABB","ABCC","ABAB","ABA","AAB","AAA"],
                                ["structural","progressive","unstable","reverted","signal","stable"]):
            self.assertEqual(pattern(seq), expected)

    def test_missing(self):
        self.assertEqual(pattern([1,None,2]),"unknown")
        r = dict(scope="tool",id="1",fields={"gate":False})
        self.assertEqual(observe([r,r])["status"],"duplicate")
        self.assertEqual(observe([r,dict(r,id="2",scope="other")])["status"],"incomparable")

    def test_worker(self):
        a,b = trace("a"),trace("b","2")
        self.assertEqual(missions([a,b,b])["fields"]["worker/a"],"unknown")
        self.assertEqual(missions([a,b,trace("c","2")])["fields"]["worker/a"],"structural")
