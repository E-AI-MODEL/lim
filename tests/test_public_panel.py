import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from ingestion import Archive,record,collect,sha,input_registry
from public_panel import (registry_sources,project_rows,panel_report,validate_source,validate_fields,USGS_FIELDS,NOAA_FIELDS,TREASURY_FIELDS)

S={s["id"]:s for s in registry_sources()}
def doc(sid):
    if sid=="usgs-earthquakes":
        return {"type":"FeatureCollection","metadata":{"count":2},"features":[{"id":"usabc123","properties":{"net":"us","type":"earthquake","mag":4.3,"status":"reviewed","magType":"mb","updated":1798771044040,"place":"ignored"},"geometry":{"type":"Point","coordinates":[10,20,50]}},{"id":"else123","properties":{"net":"other","type":"earthquake"}}]}
    if sid=="noaa-water-stations":
        return {"count":2,"stations":[{"id":"1611400","tidal":True,"greatlakes":False,"lat":21.95,"lng":-159.35,"name":"discard"},{"id":"9414290","tidal":True,"greatlakes":False,"lat":37.8,"lng":-122.46}]}
    return {"meta":{},"data":[{"record_date":"2026-12-30","tot_pub_debt_out_amt":"100.01","debt_held_public_amt":"50.01","intragov_hold_amt":"50.00","extra":"discard"}]}
class Client:
    count=0
    def __init__(self,sid):self.sid=sid
    def fetch(self,url):self.count+=1;return json.dumps(doc(self.sid)).encode()
class PublicPanelTests(unittest.TestCase):
    def test_strict_registry_and_source_projection(self):
        for sid,s in S.items():
            validate_source(s)
            with self.assertRaises(ValueError):validate_source({**s,"max_rows":999})
            rows=project_rows(s,json.dumps(doc(sid)).encode())
            self.assertNotIn("discard",json.dumps(rows));self.assertNotIn("ignored",json.dumps(rows))
            for loc,f,_ in rows:validate_fields(s,loc,f)
        self.assertEqual(len(project_rows(S["usgs-earthquakes"],json.dumps(doc("usgs-earthquakes")).encode())),1)
        bad=doc("noaa-water-stations");bad["stations"][0]["lat"]="private_text"
        with self.assertRaises(ValueError):project_rows(S["noaa-water-stations"],json.dumps(bad).encode())
        bad=doc("treasury-debt");bad["data"][0]["tot_pub_debt_out_amt"]=100.01
        with self.assertRaises(ValueError):project_rows(S["treasury-debt"],json.dumps(bad).encode())
    def test_repeat_identity_and_scope(self):
        for sid,s in S.items():
            with tempfile.TemporaryDirectory() as d:
                a=Archive(d,{sid:s});f=Client(sid)
                with patch("ingestion.utc",return_value="2027-01-01T04:10:00+00:00"):
                    r,stats=collect({sid:s},set(),f);self.assertEqual(stats[0]["failed_documents"],0)
                    self.assertTrue(r);a.append(r)
                    same,stats=collect({sid:s},a.documents(),f);self.assertEqual(same,[]);self.assertEqual(f.count,1)
                stamp="2027-01-01T05:10:00+00:00" if s["cadence"]=="hour" else "2027-01-02T04:10:00+00:00"
                with patch("ingestion.utc",return_value=stamp):
                    again,stats=collect({sid:s},a.documents(),f)
                self.assertEqual([x["scope"] for x in r],[x["scope"] for x in again])
                self.assertEqual([x["fields"] for x in r],[x["fields"] for x in again])
                self.assertNotEqual(r[0]["id"],again[0]["id"])
                a.append(again);self.assertEqual(a.rebuild(Path(d)/"index.sqlite"),2*len(r))
                summary=panel_report(a.records())["sources"][sid]
                self.assertEqual(summary["repeat_entities"],len(r));self.assertEqual(summary["comparable_pairs"],len(r))
                self.assertEqual(summary["changed_pairs"],0)
    def test_known_change_unknown_gap_and_no_cross_entity(self):
        s=S["usgs-earthquakes"];sid=s["id"];rows=[]
        for i,mag in enumerate([4.3,4.4,None,4.7]):
            f=project_rows(s,json.dumps(doc(sid)).encode())[0][1].copy();f[USGS_FIELDS[0]]=mag
            hour=[0,1,2,4][i];stamp=f"2027-01-01T{hour:02}:00:00+00:00"
            rows.append(record(s,revision="a"*40,locator="usabc123",document_key=f"snapshot:2027-01-01T{hour:02}:usabc123",raw_sha="a"*64,fields=f,observed_at=stamp,source_time="2027-01-01T00:00:00+00:00"))
        report=panel_report(rows)["sources"][sid]
        self.assertEqual(report["changed_pairs"],1);self.assertEqual(report["unknown_pairs"],1);self.assertEqual(report["gap_pairs"],1)
        self.assertEqual(report["known_field_changes"],1)
    def test_unrelated_fields_rejected_and_bucket_binding(self):
        s=S["treasury-debt"];r, _=collect({s["id"]:s},set(),Client(s["id"]))
        bad=copy.deepcopy(r[0]);bad["fields"]["private"]="x"
        with tempfile.TemporaryDirectory() as d:
            a=Archive(d,{s["id"]:s})
            with self.assertRaises(ValueError):a.append([bad])
            bad=copy.deepcopy(r[0]);bad["scope"]="other/source"
            with self.assertRaises(ValueError):a.append([bad])
