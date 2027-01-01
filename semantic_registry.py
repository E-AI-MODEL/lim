"""LIM semantic vocabulary v1 and source-scoped deterministic adapters.

Only explicitly reviewed field mappings become facts. Similar text is not
evidence of an equivalent role, scope, unit or execution state.
"""
import json
from longitudinal import digest
from lim import project

# Canonical, versioned registry artifact; code consumes the identical reviewed bindings.
from pathlib import Path
reg=json.loads((Path(__file__).parent/"eai_lim"/"semantic-registry-v1.json").read_text())
VERSION=reg["version"]
if VERSION!="lim-semantic-v1":raise ValueError("unexpected registry version")
CONCEPTS={k:tuple(v) for k,v in reg["concepts"].items()}
CONTRACTS=reg["contracts"]
SOURCES=reg["sources"]
if any(x not in CONCEPTS for m in CONTRACTS.values() for x in m.values()) or set(CONTRACTS)!=set(SOURCES):raise ValueError("invalid canonical registry")
# No data values from arbitrary unregistered fields are retained.
def valid(kind,value):
    if kind=="string":
        return isinstance(value,str) and bool(value.strip()) and len(value)<=1024
    if kind=="string_set":
        return isinstance(value,list) and all(valid("string",x) for x in value)
    if kind=="selector":
        return valid("string",value) or (valid("string_set",value) and bool(value))
    if kind=="positive_integer":
        return type(value) is int and value>0
    if kind=="positive_number":
        return type(value) in (float,int) and 0<value<float("inf")
    if kind=="worker_set":
        return isinstance(value,list) and bool(value) and all(isinstance(x,(list,tuple)) and len(x)==3 and all(valid("string",v) for v in x) for x in value)
    return False


def normalize(kind,value):
    if kind in ("string_set","worker_set"):
        return sorted(set(tuple(x) if isinstance(x,list) else x for x in value))
    if kind=="selector" and isinstance(value,list):return sorted(set(value))
    return value


def resolve(contract,path,*,layer=None,kind=None):
    """Resolve labels only within a declared source contract."""
    concept=CONTRACTS.get(contract,{}).get(path)
    if concept is None:return {"status":"unmapped","concept":None}
    expected_layer,expected_kind,_=CONCEPTS[concept]
    if (layer is not None and layer!=expected_layer) or (kind is not None and kind!=expected_kind):
        return {"status":"incompatible","concept":None}
    return {"status":"mapped","concept":concept,"layer":expected_layer,"kind":expected_kind}


def map_fields(contract,entity,fields):
    """Canonical allowlisted fields and a separate mapping receipt.
    Unknown source fields are counted, their values and text are never stored.
    """
    if contract not in CONTRACTS:raise ValueError("unreviewed source contract")
    if not valid("string",entity) or not isinstance(fields,dict):raise ValueError("invalid input")
    if contract=="eaiwork-trace-v1" and entity!="mission" and not entity.startswith("task:"):
        raise ValueError("EAIwork entity must be mission or task:<id>")
    if contract=="github-workflow-v1" and not entity.startswith(("job:","step:")):
        raise ValueError("workflow entity must identify job or step")
    observations=[];projection={}
    for path,concept in sorted(CONTRACTS[contract].items()):
        # Entity contexts are distinct; an action manifest cannot assert a task fact.
        if contract=="eaiwork-trace-v1" and not path.startswith("mission." if entity=="mission" else "task."):continue
        if contract=="github-workflow-v1" and not path.startswith("step." if entity.startswith("step:") else "job."):continue
        layer,kind,_=CONCEPTS[concept];present=path in fields
        raw=fields.get(path);status="mapped" if valid(kind,raw) else "unknown"
        item=normalize(kind,raw) if status=="mapped" else None
        key=f"{layer}/{concept}/{entity}"
        projection[key]=item
        observations.append({"path":path,"concept":concept,"layer":layer,"kind":kind,
                             "entity":entity,"status":status,"present":present})
    return {"contract":contract,"semantic_version":VERSION,"fields":projection,
            "receipt":observations,"unknown_input_fields":sum(k not in CONTRACTS[contract] for k in fields),
            "source":SOURCES[contract]}


def project_eaiwork(trace):
    """Actual EAIwork trace adapter; reject incomplete event history."""
    plan,_,_,route=project(trace)
    if route is None:raise ValueError("incomplete trace")
    mapped=[map_fields("eaiwork-trace-v1","mission",{"mission.executionPreference":trace["mission"].get("executionPreference")})]
    for t in trace["tasks"]:
        complete=[a for a in t["attempts"] if a.get("status")=="completed"]
        data={"task.dependsOn":t["dependsOn"],"task.taskKind":t["taskKind"],"task.effect":t["effect"],
              "task.inputSource":t.get("inputSource"),"task.evidenceAtomIds":t.get("evidenceAtomIds"),
              "task.completedWorkerBindings":[[a.get("workerId"),a.get("workerVersion"),a.get("adapterId")] for a in complete]}
        mapped.append(map_fields("eaiwork-trace-v1","task:"+t["id"],data))
    fields={k:v for m in mapped for k,v in m["fields"].items()}
    return {"contract":"eaiwork-trace-v1","semantic_version":VERSION,"fields":fields,
            "receipt":[r for m in mapped for r in m["receipt"]],"source_sha256":digest(trace)}


def project_action(metadata):
    """GitHub action metadata already parsed by caller, not workflow execution."""
    runs=metadata.get("runs")
    if not isinstance(runs,dict):raise ValueError("missing runs declaration")
    return map_fields("github-action-metadata-v1","action",
                      {"runs.using":runs.get("using"),"runs.main":runs.get("main")})


def project_panel(panel):
    # The observed UI displays its numeric learning rate as text; transform only
    # a bounded decimal representation, never code or arbitrary free text.
    data={k:panel[k] for k in CONTRACTS["teachable-machine-panel-v1"] if k in panel}
    raw=data.get("learning_rate")
    if isinstance(raw,str) and len(raw)<=32:
        try:data["learning_rate"]=float(raw)
        except ValueError:pass
    return map_fields("teachable-machine-panel-v1","image-training",data)


def compatible_concepts(layer,kind):
    if layer is None or kind is None:return []
    return sorted(k for k,(l,t,_) in CONCEPTS.items() if l==layer and t==kind)
