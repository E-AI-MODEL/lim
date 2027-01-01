import json
import unittest
from semantic_registry import resolve,map_fields,project_eaiwork,project_action,project_panel,CONCEPTS,CONTRACTS
from test_drift import trace

class Semantic(unittest.TestCase):
    def test_scoped_bindings(self):
        for contract,bindings in CONTRACTS.items():
            for path,concept in bindings.items():
                layer,kind,_=CONCEPTS[concept]
                self.assertEqual(resolve(contract,path,layer=layer,kind=kind)["concept"],concept)
                self.assertEqual(resolve("unknown-source",path)["status"],"unmapped")
                self.assertEqual(resolve(contract,path,layer="unknown")["status"],"incompatible")
    def test_mapped_and_unknown(self):
        r=map_fields("eaiwork-trace-v1","task:a",{"task.inputSource":"inline","task.evidenceAtomIds":[],
                     "task.dependsOn":["b","a","a"],"private_text":"do not carry"})
        self.assertEqual(r["fields"]["declared/dependency_set/task:a"],["a","b"])
        self.assertEqual(r["fields"]["declared/evidence_links/task:a"],[])
        self.assertIsNone(r["fields"]["observed/worker_binding/task:a"])
        self.assertNotIn("do not carry",json.dumps(r))
        self.assertEqual(r["unknown_input_fields"],1)
    def test_eaiwork_actual_declared_separate(self):
        r=project_eaiwork(trace("a",version="2"))
        self.assertEqual(r["fields"]["declared/input_binding/task:a"],"inline")
        self.assertEqual(r["fields"]["observed/worker_binding/task:a"],[("w","2","a")])
        self.assertEqual(r["fields"]["declared/execution_preference/mission"],"local")
        t=trace("a");t["eventsTruncated"]=True
        with self.assertRaises(ValueError):project_eaiwork(t)
    def test_action_and_visible(self):
        a=project_action({"runs":{"using":"node24","main":"dist/index.js","post":"not included"}})
        self.assertEqual(a["fields"]["declared/runtime/action"],"node24")
        self.assertNotIn("not included",json.dumps(a))
        p=project_panel({"epochs":50,"batch_size":16,"learning_rate":"0.001","rendered_release":"2.4.19"})
        self.assertEqual(p["fields"]["visible/training_learning_rate/image-training"],0.001)
        self.assertIsNone(project_panel({"learning_rate":"NaN"})["fields"]["visible/training_learning_rate/image-training"])
    def test_no_automatic_crosswalk(self):
        self.assertEqual(resolve("github-workflow-v1","workerId")["status"],"unmapped")
        self.assertEqual(resolve("eaiwork-trace-v1","task.completedWorkerBindings",layer="declared")["status"],"incompatible")


class Routing(unittest.TestCase):
    def test_candidate_cannot_override_contract(self):
        from minilm_suggest import resolve_or_suggest
        class Spy:
            called=0
            def rank(self,*args,**kwargs):
                self.called+=1
                return dict(status="candidate",accepted_mapping=None,suggestions=[{"concept":"input_binding"}])
        m=Spy()
        self.assertEqual(resolve_or_suggest(m,"eaiwork-trace-v1","task.inputSource","","declared","string")["status"],"mapped")
        self.assertEqual(resolve_or_suggest(m,"eaiwork-trace-v1","task.inputSource","","observed","string")["status"],"abstain")
        self.assertEqual(m.called,0)
        self.assertIsNone(resolve_or_suggest(m,"unreviewed","input provider","configured source","declared","string")["accepted_mapping"])
        self.assertEqual(m.called,1)


class IndexBridge(unittest.TestCase):
    def test_only_reviewed_projection(self):
        from semantic_adapter import project,index_projection
        from lim_vector import VectorStore,canonical
        s=VectorStore()
        p=project("github-action-metadata-v1",{"runs":{"using":"node24","main":"dist/index.js"}})
        kw=dict(scope="checkout",observation_id="v6",observed_at="2027-01-01T10:00:00Z")
        lid=index_projection(s,**kw,projection=p)
        self.assertEqual(canonical(s.read(lid)["fields"]),canonical(p["fields"]))
        p["fields"]["invented"]="unverified"
        with self.assertRaises(ValueError):index_projection(s,**kw,projection=p)
        with self.assertRaises(ValueError):index_projection(s,**kw,projection={"status":"candidate"})
        s.close()
