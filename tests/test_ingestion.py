import copy
import json
from pathlib import Path
import tempfile
import unittest
from ingestion import (Archive,record,collect,action_projection,receipt_projection,
                        git_blob,sha,input_registry,local_records)

TEST={"id":"fixtures","kind":"synthetic-test","repo":"example/fixture","contract":"fixture-v1","evidence_kind":"synthetic_test"}
ACTION={"id":"test-action","kind":"github_action_releases","repo":"actions/checkout","tag_limit":1,"contract":"github-action-metadata-v1","evidence_kind":"declared_release_configuration"}

def fixture_record(n,source=TEST):
    return record(source,revision="a"*40,locator=f"test/{n}",document_key=f"doc-{n}",
                  raw_sha="b"*64,fields={"declared/runtime/action":"node24","declared/entrypoint/action":"dist/index.js"},
                  observed_at="2027-01-01T10:00:00Z")

class IngestionTests(unittest.TestCase):
    def test_action_and_untrusted_fields(self):
        raw=b"name: sample\nruns:\n  using: 'node24'\n  main: dist/index.js\n  post: secret\n"
        self.assertEqual(action_projection(raw),{"declared/runtime/action":"node24","declared/entrypoint/action":"dist/index.js"})
        with self.assertRaises(ValueError):action_projection(b"runs:\n  using: node24\n  using: node20\n")
        with self.assertRaises(ValueError):action_projection(b"runs:\n  using: !unsafe node24\n")
        r=receipt_projection({"worker":"w","version":"1.0","sourceSha256":"a"*64,"inputs":"private","outputs":"private"})
        self.assertEqual(r["observed/worker_identity"],"w")
        self.assertNotIn("private",json.dumps(r))
    def test_reviewed_legacy_publish_plugin(self):
        raw=b"name: Upload a Build Artifact\nruns:\n  # runner plugin\n  plugin: 'publish'\n"
        self.assertEqual(action_projection(raw),{"declared/runtime/action":"runner-plugin","declared/entrypoint/action":None})
        for plugin in (b"checkout",b"checkoutV1_1"):
            self.assertEqual(action_projection(b"runs:\n  plugin: "+plugin+b"\n"),{"declared/runtime/action":"runner-plugin","declared/entrypoint/action":None})
        for bad in (b"runs:\n  plugin: arbitrary\n",b"runs:\n  plugin: publish\n  using: node20\n",b"runs:\n  plugin: publish\n  plugin: publish\n"):
            with self.assertRaises(ValueError):action_projection(bad)
    def test_archive_atomic_duplicate_conflict_and_replay(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/"archive";archive=Archive(root,{TEST["id"]:TEST})
            result=archive.append(fixture_record(i) for i in range(1001))
            self.assertEqual(result,{"added":1001,"duplicates":0,"new_shards":5})
            self.assertEqual(archive.append([fixture_record(0)]),{"added":0,"duplicates":1,"new_shards":0})
            self.assertEqual(len(archive.documents()),1001)
            self.assertEqual(archive.rebuild(Path(d)/"index.db"),1001)
            other=record(TEST,revision="a"*40,locator="test/0",document_key="doc-0",raw_sha="c"*64,
                         fields={"declared/runtime/action":"node24","declared/entrypoint/action":"dist/index.js"},observed_at="2027-01-01T10:00:01Z")
            with self.assertRaises(ValueError):archive.append([fixture_record(2000),other])
            self.assertEqual(sum(1 for _ in archive.records()),1001)
    def test_tamper(self):
        with tempfile.TemporaryDirectory() as d:
            a=Archive(d,{TEST["id"]:TEST});a.append([fixture_record(0)])
            path=a.root/a.entries()[0]["path"];path.write_bytes(path.read_bytes()+b"\n")
            with self.assertRaises(ValueError):list(a.records())
    def test_source_mock_no_duplicate_fetch(self):
        class Fake:
            count=0
            def api(self,path):self.count+=1;return [{"name":"v1.2.3","commit":{"sha":"a"*40}}]
            def raw(self,*args):self.count+=1;return b"runs:\n  using: node24\n  main: dist/index.js\n"
        f=Fake();rows,status=collect({ACTION["id"]:ACTION},set(),f)
        self.assertEqual(len(rows),1)
        self.assertEqual(f.count,2)
        docs={(ACTION["id"],rows[0]["document_key"])}
        rows,status=collect({ACTION["id"]:ACTION},docs,f)
        self.assertEqual(rows,[]);self.assertEqual(f.count,3)
    def test_backfill_skips_seen_newest_and_fills_next(self):
        src={**ACTION,"tag_pages":2}
        class Fake:
            count=0
            def api(self,path):
                self.count+=1
                if "page=2" in path:return [{"name":"v0.9.9","commit":{"sha":"b"*40}}]
                return [{"name":f"v1.0.{i}","commit":{"sha":"a"*40}} for i in range(100)]
            def raw(self,*args):self.count+=1;return b"runs:\n  using: node24\n  main: dist/index.js\n"
        docs={(src["id"],f"v1.0.{i}:{'a'*40}:action.yml") for i in range(100)}
        f=Fake();records,stats=collect({src["id"]:src},docs,f)
        self.assertEqual(len(records),1)
        self.assertEqual(records[0]["source_version"],"v0.9.9")
        self.assertEqual(f.count,3)
    def test_npm_uses_only_metadata_facts(self):
        from ingestion import npm_projection
        p=npm_projection({"engines":{"node":">=18"},"dependencies":{"x":"^1.0.0"},"peerDependencies":{"secret":"https://user@example.com/x"},"author":"private","scripts":{"postinstall":"do not run"}})
        self.assertEqual(p["declared/dependencies"],[["x","^1.0.0"]])
        self.assertIsNone(p["declared/peer_dependencies"])
        self.assertNotIn("private",json.dumps(p))
        self.assertNotIn("do not run",json.dumps(p))
        source={"id":"npm-test","kind":"npm_package_releases","repo":"npm/test","package":"test","version_limit":1,"contract":"npm-package-metadata-v1","evidence_kind":"declared_package_configuration"}
        class Fake:
            def npm(self,pkg):
                self.assert_pkg=pkg
                return json.dumps({"name":"test","versions":{"1.0.0":{"name":"test","version":"1.0.0","dist":{"shasum":"a"*40},"engines":{"node":">=20"},"dependencies":{}}}}).encode()
        f=Fake();rows,status=collect({"npm-test":source},set(),f)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["fields"]["declared/dependencies"],[])
        self.assertEqual(rows[0]["revision"],"a"*40)
        self.assertEqual(collect({"npm-test":source},{("npm-test",rows[0]["document_key"])},f)[0],[])
    def test_local_semantic_route(self):
        source={"id":"local","kind":"local_semantic","repo":"example/config","contract":"otel-resource-v1","public_nonpersonal":True,"evidence_kind":"reported_service_metadata"}
        r=list(local_records(source,[json.dumps({"revision":"a"*40,"locator":"sample","entity":"service","payload":{"service.name":"public-component","service.version":"v1","private":"should not be stored"}})]))[0]
        self.assertEqual(r["fields"]["observed/service_name/service"],"public-component")
        self.assertNotIn("should not be stored",json.dumps(r))
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(Archive(d,{"local":source}).append([r])["added"],1)
