import json
import importlib.util
from pathlib import Path
import tempfile
import unittest
import subprocess
from datetime import datetime,timezone,timedelta
from xml.etree import ElementTree
from eai_lim.project import capture,generate_report,release
from project_multi import draft_config,approve_config,load_multi,verified_batches,report_multi
from project_manifests import detected,project_manifest
from project_signal import signal_svg,public_state

def repo(root,*args):
    return subprocess.run(["git","-C",str(root),*args],check=True,capture_output=True,text=True).stdout.strip()

def create_files(root):
    root.joinpath("package.json").write_text('{"engines":{"node":">=20"},"dependencies":{"react":"^19"},"devDependencies":{},"version":"1.0.0"}')
    root.joinpath("pyproject.toml").write_text('[project]\nversion="1.0.0"\nrequires-python=">=3.11"\ndependencies=["requests>=2"]\n[build-system]\nrequires=["setuptools"]')
    root.joinpath("Cargo.toml").write_text('[package]\nversion="1.0.0"\nedition="2021"\nrust-version="1.85"\n[dependencies]\nserde="1"')
    root.joinpath("go.mod").write_text('module example.org/demo\ngo 1.24\ntoolchain go1.24.0\nrequire (\n example.org/lib v1.2.3\n)\n')
    root.joinpath("Dockerfile").write_text('FROM python:3.11\nUSER 1000\nRUN echo not-executed\n')
    workflow=root/".github/workflows/ci.yml";workflow.parent.mkdir(parents=True)
    workflow.write_text('on: [push, pull_request]\njobs:\n  test:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v4\n      - run: echo DO_NOT_RETAIN\n')

def approve(root,mode="file"):
    draft_config(root,mode);return approve_config(root)

@unittest.skipUnless(importlib.util.find_spec("yaml"),"YAML manifest tests require the config extra")
class MultiTests(unittest.TestCase):
    def test_detect_only_draft_all_six(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);create_files(root)
            a=detected(root);self.assertEqual(len(a),6)
            a=draft_config(root)
            self.assertTrue(a.exists());self.assertFalse((root/"lim.yaml").exists());self.assertFalse((root/".lim").exists())
            with self.assertRaises(FileExistsError):draft_config(root)
            repo(root,"init")
            approve_config(root)
            self.assertIn(".lim/",(root/".gitignore").read_text())
            with self.assertRaises(ValueError):approve_config(root)
            cfg=json.loads((root/"lim.yaml").read_text());dup={**cfg["sources"][0],"id":"duplicate"};cfg["sources"].append(dup);(root/"lim.yaml").write_text(json.dumps(cfg))
            with self.assertRaises(ValueError):load_multi(root/"lim.yaml")
    def test_six_manifests_deterministic_change_and_svg(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);create_files(root);p=approve(root)
            capture(p,".lim/batch.jsonl")
            a=generate_report(p,".lim/batch.jsonl",".lim/out")
            self.assertEqual(len(a["sources"]),6)
            self.assertTrue(all(x["status"]=="baseline" for x in a["sources"]))
            f=root/"package.json";f.write_text(f.read_text().replace(">=20",">=22"))
            for _ in range(4):capture(p,".lim/batch.jsonl")
            b=generate_report(p,".lim/batch.jsonl",".lim/out")
            result={x["id"]:x for x in b["sources"]}
            self.assertEqual(result["npm"]["status"],"persistent_drift")
            self.assertEqual(result["npm"]["timeline"][-1]["distance"],.25)
            self.assertEqual(result["python"]["status"],"unchanged")
            self.assertEqual(len({v["lim_id"] for x in b["sources"] for v in x["captures"]}),30)
            root_xml=ElementTree.fromstring((root/".lim/out/signal.svg").read_text())
            self.assertTrue(root_xml.tag.endswith("svg"))
            svg=(root/".lim/out/signal.svg").read_text()
            self.assertIn("Retained change",svg)
            self.assertNotIn("#ef7777",svg)
            self.assertIn("Measured change, not a fault rating",svg)
            self.assertIn("What changed (private report)",(root/".lim/out/report.md").read_text())
            raw=(root/".lim/batch.jsonl").read_text()
            self.assertNotIn("DO_NOT_RETAIN",raw);self.assertNotIn("not-executed",raw)
            self.assertEqual(len(list((root/".lim").glob("*.jsonl"))),1)
            self.assertEqual(b["sources"][0]["captures"][0]["batch"],1)
    def test_missing_is_unknown_and_does_not_invent_hash(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);create_files(root);p=approve(root)
            capture(p,".lim/batch.jsonl");(root/"Dockerfile").unlink()
            b=capture(p,".lim/batch.jsonl");self.assertEqual(b["sources"]["docker"],{"status":"unavailable"})
            r=generate_report(p,".lim/batch.jsonl",".lim/out");dock=next(s for s in r["sources"] if s["id"]=="docker")
            self.assertIsNone(dock["timeline"][-1]["distance"]);self.assertEqual(dock["status"],"unknown")
            self.assertIn('Incomplete data',signal_svg(r));self.assertEqual(len(dock["captures"]),1)
    def test_revisions_same_for_all_sources(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);create_files(root);repo(root,"init");repo(root,"config","user.email","lim@example.invalid");repo(root,"config","user.name","LIM");repo(root,"add",".");repo(root,"commit","-m","base");repo(root,"tag","v1.0.0")
            p=approve(root,"git");f=root/"Dockerfile";f.write_text(f.read_text().replace("3.11","3.12"));repo(root,"add","Dockerfile");repo(root,"commit","-m","change");repo(root,"tag","v1.1.0")
            r=release(p,".lim/batch.jsonl",".lim/out","v1.1.0","v1.0.0")
            for s in r["sources"]:
                self.assertEqual([x["source_revision"] for x in s["captures"]],[repo(root,"rev-list","-n","1","v1.0.0"),repo(root,"rev-list","-n","1","v1.1.0")])
            self.assertEqual(next(x for x in r["sources"] if x["id"]=="docker")["status"],"change_detected")
    def test_repeated_git_revision_does_not_inflate_window(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);create_files(root);repo(root,"init");repo(root,"config","user.email","lim@example.invalid");repo(root,"config","user.name","LIM");repo(root,"add",".");repo(root,"commit","-m","base")
            p=approve(root,"git");cfg=json.loads(p.read_text());cfg["frequency"]="manual";p.write_text(json.dumps(cfg))
            capture(p,".lim/history.jsonl",repo(root,"rev-parse","HEAD"))
            f=root/"Dockerfile";f.write_text(f.read_text().replace("3.11","3.12"));repo(root,"add","Dockerfile");repo(root,"commit","-m","change")
            for _ in range(5):capture(p,".lim/history.jsonl",repo(root,"rev-parse","HEAD"))
            r=generate_report(p,".lim/history.jsonl",".lim/out")
            self.assertEqual(next(x for x in r["sources"] if x["id"]=="docker")["status"],"change_detected")
    def test_malformed_workflow_preserves_healthy_sources(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);create_files(root);p=approve(root)
            (root/".github/workflows/ci.yml").write_text("jobs: [broken")
            batch=capture(p,".lim/history.jsonl")
            self.assertEqual(batch["sources"]["workflow-ci"],{"status":"unavailable"})
            self.assertEqual(batch["sources"]["npm"]["status"],"captured")
            self.assertEqual(len([s for s in batch["sources"].values() if s["status"]=="captured"]),5)
    def test_nested_config_uses_its_own_blob(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);repo(root,"init");repo(root,"config","user.email","lim@example.invalid");repo(root,"config","user.name","LIM")
            nested=root/"service";nested.mkdir()
            (root/"package.json").write_text('{"version":"root"}')
            (nested/"package.json").write_text('{"version":"nested"}')
            repo(root,"add",".");repo(root,"commit","-m","two manifests")
            p=approve(nested,"git")
            row=capture(p,".lim/ledger.jsonl")
            obs=row["sources"]["npm"]["observation"]
            self.assertEqual(obs["fields"]["declared/package-version"],"nested")
            self.assertEqual(obs["source"],"git:service/package.json")
            (root/"package.json").unlink();repo(root,"add","-u");repo(root,"commit","-m","remove root")
            row=capture(p,".lim/ledger.jsonl")
            self.assertEqual(row["sources"]["npm"]["observation"]["fields"]["declared/package-version"],"nested")
            generate_report(p,".lim/ledger.jsonl",".lim/out")
    def test_revisited_distinct_revision_not_counted(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);repo(root,"init");repo(root,"config","user.email","lim@example.invalid");repo(root,"config","user.name","LIM")
            f=root/"package.json";refs=[]
            for i in range(7):
                f.write_text(json.dumps({"engines":{"node":">=20" if i<5 else ">=22"},"dependencies":{},"devDependencies":{},"version":"1.0.0","unused":i}))
                repo(root,"add","package.json");repo(root,"commit","-m",str(i));refs.append(repo(root,"rev-parse","HEAD"))
            p=approve(root,"git");c=json.loads(p.read_text());c["frequency"]="manual";p.write_text(json.dumps(c))
            for rev in refs:capture(p,".lim/history.jsonl",rev)
            result=generate_report(p,".lim/history.jsonl",".lim/out")
            self.assertEqual(result["sources"][0]["status"],"change_detected")
            before=(root/".lim/history.jsonl").read_bytes()
            with self.assertRaisesRegex(ValueError,"revisited"):capture(p,".lim/history.jsonl",refs[5])
            self.assertEqual((root/".lim/history.jsonl").read_bytes(),before)
            result=generate_report(p,".lim/history.jsonl",".lim/out")
            self.assertEqual(result["sources"][0]["status"],"change_detected")
            self.assertIn("GIT REVISION ORDER",signal_svg(result))
            self.assertIn("Measured change, not a fault rating",signal_svg(result))
            self.assertIn("Change observed",signal_svg(result))
    def test_tamper_and_contract_change_fail(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);create_files(root);p=approve(root);capture(p,".lim/batch.jsonl")
            r=json.loads(p.read_text());r["project"]="different";p.write_text(json.dumps(r))
            with self.assertRaises(ValueError):generate_report(p,".lim/batch.jsonl",".lim/out")
            r["project"]=root.name;p.write_text(json.dumps(r))
            f=root/".lim/batch.jsonl";f.write_text(f.read_text().replace(">=20",">=99"))
            with self.assertRaises(ValueError):generate_report(p,".lim/batch.jsonl",".lim/out")
    def test_workflow_on_and_typed_data(self):
        result=project_manifest(b'on: [push, pull_request]\njobs: {test: {runs-on: linux, steps: [{uses: actions/checkout@v4}]}}',"workflow")
        self.assertEqual(result["events"],["push","pull_request"])
        self.assertEqual(result["action-refs"],["actions/checkout@v4"])
        with self.assertRaises(ValueError):project_manifest(b'FROM ${BASE}',"docker")
        with self.assertRaises(ValueError):project_manifest(b'module demo\nrequire (\n',"go")
    def test_stale_is_explicit(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);create_files(root);p=approve(root);cfg=json.loads(p.read_text());cfg["frequency"]="hourly";p.write_text(json.dumps(cfg));capture(p,".lim/batch.jsonl")
            r=generate_report(p,".lim/batch.jsonl",".lim/out")
            future=datetime.fromisoformat(r["latest_at"])+timedelta(hours=2)
            self.assertTrue(public_state(r,future)[0]);self.assertIn("STALE AT RENDER",signal_svg(r,as_of=future))
