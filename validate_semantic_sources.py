"""Source replay for canonical mappings; no vendor runtime or hidden-state inference."""
import json
from pathlib import Path
from collections import Counter
from semantic_adapter import project,index_projection
from lim_vector import canonical,VectorStore,code
from drift import snapshot
from semantic_registry import VERSION

ROOT=Path(__file__).parent
histories=[json.loads(line) for line in (ROOT/"series-evidence/inputs.jsonl").read_text().splitlines()]
s=VectorStore();counts=Counter();mapped=unknown=0
for rows in histories:
    for r in rows:
        t=r["trace"];p=project("eaiwork-trace-v1",t)
        expected={}
        plan,workers,sources,route=__import__("lim").project(t)
        expected["declared/execution_preference/mission"]=t["mission"].get("executionPreference")
        for task in t["tasks"]:
            entity="task:"+task["id"]
            expected["declared/dependency_set/"+entity]=sorted(set(plan[task["id"]][2]))
            expected["declared/task_kind/"+entity]=plan[task["id"]][0]
            expected["declared/task_effect/"+entity]=plan[task["id"]][1]
            expected["declared/input_binding/"+entity]=sources[task["id"]]
            expected["declared/evidence_links/"+entity]=sorted(set(task["evidenceAtomIds"])) if task.get("evidenceAtomIds") is not None else None
            expected["observed/worker_binding/"+entity]=sorted({(a["workerId"],a["workerVersion"],a["adapterId"]) for a in task["attempts"] if a["status"]=="completed"}) or None
        assert canonical(expected)==canonical(p["fields"])
        lid=index_projection(s,scope=r["scope"],observation_id=r["observation_id"],observed_at=r["observed_at"],projection=p)
        assert canonical(s.read(lid)["fields"])==canonical(p["fields"])
        counts["eaiwork_trace_parity"]+=1
        counts["eaiwork_index_parity"]+=1
        mapped+=sum(x["status"]=="mapped" for x in p["receipt"])
        unknown+=sum(x["status"]=="unknown" for x in p["receipt"])
action=[]
for i,row in enumerate(json.loads((ROOT/"semantic-evidence/action-metadata-extracts.json").read_text())):
    result=project("github-action-metadata-v1",row["metadata"])
    # preserve separately verified raw source bytes digest, not a reconstruction.
    result["source_sha256"]=row["raw_sha256"]
    lid=index_projection(s,scope="actions/checkout",observation_id=row["tag"],
                         observed_at=f"2027-01-01T10:00:0{i}Z",projection=result)
    assert canonical(s.read(lid)["fields"])==canonical(result["fields"])
    action.append({"tag":row["tag"],"commit":row["commit"],"fields":result["fields"],"source_sha256":row["raw_sha256"]})
panel=[]
tm=json.loads((ROOT/"series-evidence/teachable-machine.json").read_text())
for case in tm["cases"]:
    for i,obs in enumerate(case["observations"]):
        result=project("teachable-machine-panel-v1",obs)
        assert result["fields"]["visible/training_epochs/image-training"]==obs["epochs"]
        assert result["fields"]["visible/training_batch_size/image-training"]==obs["batch_size"]
        assert result["fields"]["visible/training_learning_rate/image-training"]==float(obs["learning_rate"])
        assert result["fields"]["visible/release_label/image-training"]==obs["rendered_release"]
        lid=index_projection(s,scope="teachable-machine:"+case["id"],observation_id=str(i),observed_at=obs["at"],projection=result)
        assert canonical(s.read(lid)["fields"])==canonical(result["fields"])
        counts["visible_panel_parity"]+=1
        counts["visible_index_parity"]+=1
        panel.append({"case":case["id"],"at":obs["at"],"fields":result["fields"]})
result={"counts":dict(counts),"eaiwork_mapped_fields":mapped,"eaiwork_unknown_fields":unknown,
        "checkout_action":action,"teachable_machine_panel":panel,
        "boundaries":"500 exporter-generated simulated traces; action metadata from four pinned releases (not execution); 25 actual earlier Teachable Machine researcher-controlled UI readings (not vendor drift). Semantic search series remain contract-separated, no cross-provider equivalence or alignment claim. Synthetic ingestion timestamps for action replay are not actual release dates."}
s.close()
(ROOT/"semantic-evidence/source-replay.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
print({k:v for k,v in result.items() if k not in ("teachable_machine_panel","checkout_action")})
