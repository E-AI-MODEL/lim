import copy
from datetime import datetime, timedelta
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from tests.test_multi_project import create_files,approve,repo
from project_multi import capture_multi,generate_multi,load_multi,verified_batches,report_multi
from project_alignment import load_goals,evaluate_alignment,state_for

def rule(id,source,field,value_type,operator,expected,required=True,evidence_kind="declared_local_configuration"):
    result=locals() | {"label":id}
    if evidence_kind in ("observed_execution","observed_runtime"):
        result["required_context"]={"build":"$batch_revision","surface":"mirror","protocol":"held-fruit-v1","comparator":"b"*40}
    return result

def goals(root,criteria):
    doc={"schema":"lim-goals-v1","id":"demo","version":"1","title":"Keep the configured application supported","criteria":criteria}
    p=root/"goals.json";p.write_text(json.dumps(doc));return p

@unittest.skipUnless(importlib.util.find_spec("yaml"),"manifest tests require config extra")
class AlignmentTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);create_files(self.root);self.config=approve(self.root)
        self.ledger=".lim/observations.jsonl";self.out=".lim/report"
    def capture(self):return capture_multi(self.config,self.ledger)
    def report(self):return generate_multi(self.config,self.ledger,self.out,"goals.json")
    def test_goal_support_improves_even_as_drift_rises(self):
        goals(self.root,[rule("runtime","npm","declared/node-runtime","string","equals",">=22"),
                        rule("runtime-dep","npm","declared/dependencies","string_map","contains_keys",["react"])])
        self.capture();before=self.report()
        self.assertEqual(before["alignment"]["status"],"not_supported")
        self.root.joinpath("package.json").write_text(self.root.joinpath("package.json").read_text().replace(">=20",">=22"))
        self.capture();after=self.report();a=after["alignment"]
        self.assertEqual(a["status"],"criteria_met");self.assertEqual(a["required"],{"met":2,"not_met":0,"unknown":0})
        r=next(c for c in a["criteria"] if c["id"]=="runtime")
        self.assertEqual(r["transition"],"improved");self.assertTrue(r["evidence"]["lim_id"].startswith("LIM2."))
        self.assertEqual(next(s for s in after["sources"] if s["id"]=="npm")["timeline"][-1]["changed"],1)
        self.assertIn("Goal alignment · Required criteria met",(self.root/self.out/"signal.svg").read_text())
    def test_unknown_evidence_not_green(self):
        goals(self.root,[rule("existing","npm","declared/node-runtime","string","equals",">=20"),
                         rule("runtime-proof","live","observed/recognition-correct","boolean","equals",True,evidence_kind="observed_runtime"),
                         rule("wrong-kind","npm","declared/node-runtime","string","equals",">=20",evidence_kind="observed_runtime"),
                         rule("unseen","npm","observed/latency","number","at_most",10,evidence_kind="observed_runtime"),
                         rule("mismatched-type","npm","declared/node-runtime","integer","equals",20)])
        self.capture();a=self.report()["alignment"];self.assertEqual(a["status"],"unknown")
        self.assertEqual(a["required"],{"met":1,"not_met":0,"unknown":4})
        self.assertEqual({r["reason"] for r in a["criteria"]},{"evaluated","source_not_configured","wrong_evidence_kind","field_not_configured","field_type_mismatch"})
    def test_missing_current_observation_does_not_reuse_prior(self):
        goals(self.root,[rule("docker","docker","declared/stage-count","integer","at_least",1)])
        self.capture();self.assertEqual(self.report()["alignment"]["status"],"criteria_met")
        (self.root/"Dockerfile").unlink();self.capture();r=self.report()["alignment"]
        self.assertEqual(r["status"],"unknown");self.assertIsNone(r["criteria"][0]["evidence"]);self.assertEqual(r["criteria"][0]["reason"],"current_source_unavailable")
    def test_goal_version_does_not_rewrite_ledger_or_ids(self):
        goals(self.root,[rule("a","npm","declared/node-runtime","string","equals",">=20")]);self.capture();old=self.report()
        data=(self.root/self.ledger).read_bytes()
        p=goals(self.root,[rule("a","npm","declared/node-runtime","string","equals",">=99")]);doc=json.loads(p.read_text());doc["version"]="2";p.write_text(json.dumps(doc))
        new=self.report();self.assertNotEqual(old["alignment"]["goal_sha256"],new["alignment"]["goal_sha256"])
        self.assertEqual(old["config_sha256"],new["config_sha256"]);self.assertEqual(old["sources"],new["sources"])
        self.assertEqual(data,(self.root/self.ledger).read_bytes());self.assertEqual(new["alignment"]["status"],"not_supported")
    def test_optional_criteria_visible_not_required(self):
        goals(self.root,[rule("required","npm","declared/dev-dependencies","string_map","equals",{}),
                         rule("nice","npm","declared/node-runtime","string","equals",">=999",False)])
        self.capture();r=self.report()["alignment"]
        self.assertEqual(r["status"],"criteria_met");self.assertEqual(r["counts"]["not_met"],1)
        self.assertEqual(r["required"]["not_met"],0)
    def test_stale_snapshot_and_bad_contract(self):
        cfg=json.loads(self.config.read_text());cfg["frequency"]="hourly";self.config.write_text(json.dumps(cfg))
        goals(self.root,[rule("runtime","npm","declared/node-runtime","string","equals",">=20")]);self.capture()
        root,c,h=load_multi(self.config);rows=verified_batches(root/self.ledger,c,h);report=report_multi(c,h,rows);g,gh=load_goals(root,"goals.json")
        a=evaluate_alignment(c,h,rows,report,g,gh,as_of=datetime.fromisoformat(rows[-1]["observed_at"])+timedelta(hours=2))
        self.assertEqual(a["status"],"unknown");self.assertEqual(a["captured_status"],"criteria_met")
        goals(self.root,[rule("bad","npm","declared/node-runtime","string","at_least",22)])
        with self.assertRaises(ValueError):self.report()
    def test_numeric_and_set_operators(self):
        goals(self.root,[rule("stage","docker","declared/stage-count","integer","at_most",1),
                         rule("docker-base","docker","declared/base-images","string_set","contains_all",["python:3.11"]),
                         rule("exclusion","docker","declared/base-images","string_set","contains_none",["python:2.7"]),
                         rule("package-versions","npm","declared/dependencies","string_map","map_contains",{"react":"^19"}),
                         rule("no-dependency","npm","declared/dependencies","string_map","excludes_keys",["@unknown/pkg"]),
                         rule("not-equal","npm","declared/node-runtime","string","not_equals",">=1")])
        self.capture();r=self.report()["alignment"];self.assertEqual(r["required"]["met"],6)
    def test_runtime_evidence_context_wrong_build_or_surface_remains_unknown(self):
        criterion=rule("runtime","run","observed/pass","boolean","equals",True,evidence_kind="observed_execution")
        fields={"observed/pass":True,"observed/subject-build":"a"*40,"observed/surface":"mirror","observed/protocol":"held-fruit-v1","observed/comparator":"b"*40}
        types={k:("boolean" if k=="observed/pass" else "string") for k in fields}
        obs={"fields":fields,"evidence_kind":"observed_execution","observation_id":"sample","source_sha256":"a"*64,"source_revision":"receipt","observed_at":"2027-01-01T00:00:00Z"}
        batch={"revision":"a"*40,"record_sha256":"f"*64,"sources":{"run":{"observation":obs}}}
        evidence={("run","sample"):{"lim_id":"LIM2.synthetic-fixture","source_sha256":"a"*64,"source_revision":"receipt","observed_at":obs["observed_at"],"record_sha256":"f"*64}}
        self.assertEqual(state_for(criterion,batch,{"run":types},evidence)["state"],"met")
        for field,value,reason in (("observed/subject-build","c"*40,"build"),("observed/surface","standalone","surface"),("observed/protocol","different","protocol"),("observed/comparator","d"*40,"comparator")):
            with self.subTest(field=field):
                bad=copy.deepcopy(batch);bad["sources"]["run"]["observation"]["fields"][field]=value
                result=state_for(criterion,bad,{"run":types},evidence)
                self.assertEqual(result["state"],"unknown")
                self.assertEqual(result["reason"],"evidence_context_mismatch:"+reason)
    def test_goal_requires_exact_source_evidence_reference(self):
        goals(self.root,[rule("runtime","npm","declared/node-runtime","string","equals",">=20")]);self.capture()
        root,c,h=load_multi(self.config);rows=verified_batches(root/self.ledger,c,h);report=report_multi(c,h,rows);g,gh=load_goals(root,"goals.json")
        tampered=copy.deepcopy(report)
        next(s for s in tampered["sources"] if s["id"]=="npm")["captures"][0]["source_sha256"]="0"*64
        with self.assertRaisesRegex(ValueError,"reference mismatch"):evaluate_alignment(c,h,rows,tampered,g,gh)
    def test_contract_must_have_required_criteria_and_unique_ids(self):
        goals(self.root,[rule("optional","npm","declared/node-runtime","string","equals",">=20",False)])
        with self.assertRaisesRegex(ValueError,"required"):load_goals(self.root,"goals.json")
        rr=rule("duplicate","npm","declared/node-runtime","string","equals",">=20")
        goals(self.root,[rr,rr])
        with self.assertRaisesRegex(ValueError,"duplicate"):load_goals(self.root,"goals.json")
