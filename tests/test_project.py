import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from eai_lim.project import load, capture, generate_report, release, init
from project_config import parse,registry,project_fields,hash_json
from project_adapters import get_adapter,PackageAdapter
from project_store import verify_ledger
from project_report import make_report
from coordinate_index import CoordinateIndex,IndexUnavailable,exact_fallback
from lim_vector import VectorStore

def git(root,*args):
    return subprocess.run(["git","-C",str(root),*args],check=True,capture_output=True,text=True).stdout.strip()

def local_project(root):
    p=root/"lim.json"
    cfg={"schema":"lim-project-v1","project":"tests","source":{"adapter":"file","path":"settings.json"},
        "registry":{"schema":"lim-field-registry-v1","version":"demo-v1","adapter":"file",
                    "fields":[{"id":"runtime","path":["runtime"],"type":"string","layer":"declared"},
                              {"id":"enabled","path":["enabled"],"type":"boolean","layer":"declared"}]},
        "frequency":"manual","baseline":{"mode":"first_capture"}}
    p.write_text(json.dumps(cfg));(root/"settings.json").write_text(json.dumps({"runtime":"node16","enabled":True,"password":"SHOULD_NOT_APPEAR"}))
    return p,cfg

class ProjectTest(unittest.TestCase):
    def test_end_to_end_and_integrity(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);p,cfg=local_project(root);capture(p,".lim/ledger.jsonl")
            a=generate_report(p,".lim/ledger.jsonl",".lim/output")
            self.assertEqual(a["summary"]["baseline_established"],2)
            (root/"settings.json").write_text(json.dumps({"runtime":"nodejs-16"}))
            capture(p,".lim/ledger.jsonl")
            b=generate_report(p,".lim/ledger.jsonl",".lim/output")
            self.assertEqual(b["summary"]["changed"],1);self.assertEqual(b["summary"]["unknown"],1)
            self.assertEqual(b["fields"][1]["window_pattern"],"signal")
            self.assertTrue((root/".lim/output/report.md").exists())
            self.assertFalse((root/".lim/output/index.sqlite").exists())
            self.assertTrue(b["captures"][-1]["lim_id"].startswith("LIM2."))
            raw=(root/".lim/ledger.jsonl").read_text();self.assertNotIn("SHOULD_NOT_APPEAR",raw)
            (root/".lim/ledger.jsonl").write_text(raw.replace("nodejs-16","node20"))
            with self.assertRaises(ValueError):generate_report(p,".lim/ledger.jsonl",".lim/output")
    def test_aliases_are_explicit_and_versioned(self):
        with tempfile.TemporaryDirectory() as d:
            _,c=local_project(Path(d));r=c["registry"]
            self.assertNotEqual(project_fields({"runtime":"node16"},r),project_fields({"runtime":"nodejs-16"},r))
            r["fields"][0]["aliases"]={"nodejs-16":"node16"}
            registry(r)
            self.assertEqual(project_fields({"runtime":"node16"},r),project_fields({"runtime":"nodejs-16"},r))
    def test_audit_expected_and_changed_config_fails_closed(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);p,c=local_project(root);c["baseline"]={"mode":"expectations","values":{"declared/enabled":False}}
            p.write_text(json.dumps(c));capture(p,".lim/ledger.jsonl")
            self.assertEqual(generate_report(p,".lim/ledger.jsonl",".lim/report")["summary"]["changed"],1)
            c["registry"]["version"]="demo-v2";p.write_text(json.dumps(c))
            with self.assertRaises(ValueError):generate_report(p,".lim/ledger.jsonl",".lim/report")
    def test_path_and_schema_fail_closed(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);p,c=local_project(root)
            c["source"]["path"]="../secret.json";p.write_text(json.dumps(c))
            with self.assertRaises(ValueError):capture(p,".lim/ledger.jsonl")
            c["source"]["adapter"]=" arbitrary-shell";p.write_text(json.dumps(c))
            with self.assertRaises(ValueError):load(p)
            with self.assertRaises(ValueError):parse(b'{"a":1,"a":2}')
    @unittest.skipUnless(importlib.util.find_spec("yaml"),"optional YAML extra not installed")
    def test_yaml_templates_and_reject_unsafe(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);init("configuration",root)
            self.assertIn(".lim/",(root/".gitignore").read_text())
            capture(root/"lim.yaml",".lim/ledger.jsonl")
            self.assertEqual(generate_report(root/"lim.yaml",".lim/ledger.jsonl",".lim/report")["observations"],1)
            for raw in (b"a: 1\na: 2",b"a: &x [1]\nb: *x",b"a: !!python/object/apply:os.system ['true']"):
                with self.assertRaises((ValueError,TypeError)):parse(raw,yaml_allowed=True)
    def test_git_release_and_first_release(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);p,c=local_project(root);c["source"]["adapter"]="git";c["registry"]["adapter"]="git";c["frequency"]="release";p.write_text(json.dumps(c))
            git(root,"init");git(root,"config","user.name","LIM Test");git(root,"config","user.email","lim@example.invalid");git(root,"add","settings.json");git(root,"commit","-m","first");git(root,"tag","v1.0.0")
            first=release(p,".lim/first.jsonl",".lim/first","v1.0.0")
            self.assertEqual(first["observations"],1)
            (root/"settings.json").write_text(json.dumps({"runtime":"node20","enabled":True}))
            git(root,"add","settings.json");git(root,"commit","-m","next");git(root,"tag","v1.1.0")
            result=release(p,".lim/second.jsonl",".lim/second","v1.1.0")
            self.assertEqual(result["observations"],2);self.assertEqual(result["summary"]["changed"],1);self.assertEqual(result["evidence_kind"],"declared_version_configuration")
    def test_external_allowlists(self):
        npm=PackageAdapter("npm");pypi=PackageAdapter("pypi")
        with patch("project_adapters.fetch",return_value=json.dumps({"name":"example","version":"1.0.0","engines":{"node":">=20"},"author":"private","dependencies":{}}).encode()):
            n=npm.capture(Path("."),{"adapter":"npm","package":"example","version":"latest"})
            self.assertEqual(n.revision,"1.0.0");self.assertNotIn("author",n.document)
        with patch("project_adapters.fetch",return_value=json.dumps({"info":{"name":"example","version":"1.0.0","author":"private","requires_python":">=3.10"},"urls":[{"digests":{"sha256":"a"*64},"url":"https://ignored"}]}).encode()):
            p=pypi.capture(Path("."),{"adapter":"pypi","package":"example","version":"latest"})
            self.assertEqual(p.document["distribution_sha256"],["a"*64]);self.assertNotIn("author",p.document)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/"descriptor.json").write_text(json.dumps({"digest":"sha256:"+"a"*64,"size":150,"mediaType":"application/vnd.oci.image.manifest.v1+json","annotations":{"password":"private"}}))
            c=get_adapter({"adapter":"oci","path":"descriptor.json"}).capture(root,{"adapter":"oci","path":"descriptor.json"})
            self.assertEqual(set(c.document),{"digest","size","mediaType"})
    def test_coordinate_fallback_has_same_constraints(self):
        s=VectorStore()
        codes=[]
        for i in range(12):
            codes.append(s.add_projection(scope="s",method="m",observation_id=str(i),observed_at="2027-01-01T00:00:00Z",fields={"x":i,"y":"A" if i%2==0 else "B","z":None},source_sha="a"*64))
        cluster=codes[0].rsplit(".",1)[0];series=cluster.rsplit(".",1)[0]
        index=CoordinateIndex(s,series)
        for required in ([],["y"],["z"]):
            self.assertEqual(index.search(cluster,required_fields=required),exact_fallback(s,cluster,required_fields=required))
        with patch.object(CoordinateIndex,"MAX_STATES",2),self.assertRaises(IndexUnavailable):CoordinateIndex(s,series)
        self.assertEqual(len(exact_fallback(s,cluster,required_fields=["y"])["results"]),6);s.close()
