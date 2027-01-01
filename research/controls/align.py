"""Post-hoc exact UI goals. Run with PYTHONPATH=. python research/controls/align.py."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from project_multi import capture_multi, generate_multi
from eai_lim.surface import assess

# Explicit analyst expectations. These do not assert vendor implementation.
EXPECTED = {"2027-01-01-image": ["50","75","50"],
            "2027-01-01-gt": ["es:en","en:es","es:en"],
            "2027-01-01-bing": ["es:en","en:es","es:en"]}


def alignment(rows, root):
    sources, criteria = [], []
    for row in rows:
        sid = row["session"]
        if sid not in EXPECTED:
            raise ValueError("unrecognized observation")
        keys = ["initial","changed","restored"]
        fields = dict(zip(keys,row["values"],strict=True))
        # Use named fields to preserve a missing middle position.
        (root/(sid+".json")).write_text(json.dumps(dict(row,states=fields)))
        definitions = []
        for key,value in zip(keys,EXPECTED[sid],strict=True):
            definitions.append(dict(id=key,path=["states",key],type="string",layer="declared"))
            criteria.append(dict(id=sid+"-"+key,label="Recorded "+key,source=sid,
                field="declared/"+key,value_type="string",operator="equals",expected=value,
                required=True,evidence_kind="declared_local_configuration"))
        sources.append(dict(id=sid,source=dict(adapter="file",path=sid+".json"),
            registry=dict(schema="lim-field-registry-v1",version="controls-v1",adapter="file",fields=definitions)))
        criteria.append(dict(id=sid+"-internal",label="Independent execution evidence",source=sid+"-execution",
            field="observed/applied",value_type="boolean",operator="equals",expected=True,
            required=True,evidence_kind="reported_external_evidence"))
    config = root/"project.json"
    config.write_text(json.dumps(dict(schema="lim-project-v2",project="control-notes",frequency="manual",sources=sources)))
    (root/"goals.json").write_text(json.dumps(dict(schema="lim-goals-v1",id="recorded-states",
        version="1",title="Compare analyst notes with expected visible steps",criteria=criteria)))
    capture_multi(config,"ledger.jsonl")
    return generate_multi(config,"ledger.jsonl","report","goals.json")["alignment"]


if __name__=="__main__":
    rows = json.loads(Path(__file__).with_name("observations.json").read_text())
    for test in ("as recorded","wrong intermediate","missing intermediate"):
        if test!="as recorded":
            for row in rows:
                row["values"][1] = None if test.startswith("missing") else "unexpected"
        with TemporaryDirectory() as d:
            result = alignment(rows,Path(d))
            print(test,result["counts"],result["status"])
            print([assess(dict(zip(("initial","changed","restored"),r["values"])))["criteria"]["edit"] for r in rows])
