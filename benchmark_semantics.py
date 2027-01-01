"""Controlled exact-map and candidate-encoder comparison; no model writes to LIM facts."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import re
import statistics
import time
from semantic_registry import CONCEPTS,CONTRACTS,resolve,compatible_concepts,project_eaiwork,project_action,project_panel
from minilm_suggest import MiniLM,clean,resolve_or_suggest
from longitudinal import digest

# These independent-from-model-output, author-written descriptions are a held-out
# controlled test, not a population survey or an independently authored gold set.
PARAPHRASES={
 "dependency_set":[("predecessors","jobs that must finish before this one begins"),("blocked by","list of upstream task identifiers")],
 "execution_preference":[("compute placement choice","where processing is intended to happen, local or hosted"),("preferred processing location","requested compute placement rather than measured machine")],
 "runner_selector":[("host eligibility","label requirements for choosing a runner"),("worker host filters","operating system and machine constraints for scheduling")],
 "task_kind":[("operation category","kind of configured task in a process"),("work class","declared class of the action being requested")],
 "task_effect":[("interaction boundary","declared local or external effect of an operation"),("side effect category","configured external versus local action effect")],
 "input_binding":[("data wiring","which earlier output or direct supplied input feeds the task"),("upstream payload source","source chosen for input material")],
 "evidence_links":[("supporting record references","identifiers of linked evidence records"),("provenance attachments","list of evidence identifiers attached to a task")],
 "runtime":[("interpreter family","selected runtime used to execute program code"),("language engine","configured JavaScript or other execution environment version")],
 "entrypoint":[("program start file","pathname of the main file to execute"),("executable module path","file targeted when the action begins")],
 "action_reference":[("component revision reference","configured reusable action name and the chosen revision"),("action pin","selected versioned reference for a pipeline step")],
 "timeout_minutes":[("maximum runtime minutes","configured time ceiling before interruption measured in minutes"),("job time allowance","upper duration limit expressed in minutes")],
 "worker_binding":[("completed implementation","identifiers and releases of workers paired with adapters used in completed attempts"),("executed components","tuples binding worker identity, version and adapter for completed task runs")],
 "service_name":[("logical service identifier","reported name shared by instances of one service component"),("application service name","reported logical service rather than machine instance")],
 "service_version":[("running service release","reported software version of the service"),("deployed component revision","reported build version of a service")],
 "deployment_environment":[("environment tier","reported staging or production deployment environment"),("deployment stage","reported deployment tier")],
 "release_label":[("interface build badge","release string shown to the user on screen"),("version footer","displayed release label, not a verified executable revision")],
 "training_epochs":[("passes over examples","number of full passes through training data displayed in settings"),("epoch count","configured count of complete dataset passes shown to user")],
 "training_batch_size":[("samples per update","number of items in each mini batch as displayed"),("mini-batch count","visible number of examples processed together in a batch")],
 "training_learning_rate":[("optimizer step scale","visible setting controlling the magnitude of parameter updates"),("step size","visible optimizer learning rate")]
}
# Explicit non-equivalent fields with the same broad types/layers as real concepts.
NEGATIVES=[
("display color","theme accent", "visible","string"),
("modelName","shown name of a model, not release identifier","visible","string"),
("uploadCount","number of uploaded photos rather than training passes","visible","positive_integer"),
("validationSamples","count of validation samples, not examples per training batch","visible","positive_integer"),
("dropoutRate","visible dropout probability","visible","positive_number"),
("loss","visible numerical objective value","visible","positive_number"),
("retryCount","configured retry attempts not duration","declared","positive_integer"),
("timeoutSeconds","configured time limit measured in seconds","declared","positive_integer"),
("maxParallel","configured maximum concurrent jobs","declared","positive_integer"),
("buildName","declared workflow display title","declared","string"),
("schedule","declared cron schedule","declared","string"),
("outputPath","location where result artifact is stored","declared","string"),
("credentialName","configuration credential reference, not component reference","declared","string"),
("runnerGroupName","runner group display name rather than selected constraints","declared","string"),
("memoryLimit","configured memory limit, not runtime","declared","string"),
("component owners","list of responsible teams","declared","string_set"),
("tags","list of descriptive labels","declared","string_set"),
("eventSubscribers","list of event subscribers, not dependencies","declared","string_set"),
("traceId","identifies a distributed trace, not a service name","observed","string"),
("modelIdentifier","reported model identifier, not service version","observed","string"),
("containerLabel","reported container instance label rather than service name","observed","string"),
("requestRegion","region observed for request, not deployment tier","observed","string")
]


def cases():
    rows=[]
    for contract,bindings in CONTRACTS.items():
        for path,concept in bindings.items():
            layer,kind,desc=CONCEPTS[concept]
            rows.append({"group":"registered","contract":contract,"path":path,"description":"",
                         "layer":layer,"kind":kind,"expected":concept})
    for concept,phrases in PARAPHRASES.items():
        layer,kind,_=CONCEPTS[concept]
        for term,desc in phrases:
            rows.append({"group":"novel","contract":"unregistered-v1","path":term,
                         "description":desc,"layer":layer,"kind":kind,"expected":concept})
    for term,desc,layer,kind in NEGATIVES:
        rows.append({"group":"negative","contract":"unregistered-v1","path":term,"description":desc,
                     "layer":layer,"kind":kind,"expected":None})
    for item in rows[:10]:
        rows.append({**item,"group":"conflict","layer":"visible" if item["layer"]!="visible" else "declared","expected":None})
    for item in rows[20:30]:
        rows.append({**item,"group":"missing_context","layer":None,"expected":None})
    random.Random(77932).shuffle(rows)
    assert len(rows)==100
    return rows


def lexical(row):
    names=compatible_concepts(row["layer"],row["kind"])
    if not names:return {"status":"abstain","suggestions":[]}
    def toks(s):return set(re.findall(r"[a-z0-9]+",clean(s).lower()))
    q=toks(row["path"]+" "+row["description"])
    ranked=[]
    for c in names:
        t=toks(c+" "+CONCEPTS[c][2]);score=len(q&t)/len(q|t) if q|t else 0
        ranked.append({"concept":c,"score":score})
    ranked.sort(key=lambda x:(-x["score"],x["concept"]))
    gap=ranked[0]["score"]-ranked[1]["score"] if len(ranked)>1 else ranked[0]["score"]
    return {"status":"candidate" if ranked[0]["score"]>=.20 and gap>=.05 else "abstain","suggestions":ranked[:3]}


def score(rows,results):
    metrics={}
    for group in sorted({r["group"] for r in rows}):
        counter={"count":0,"correct_top1_candidates":0,"wrong_candidates":0,"abstentions":0,"correct_top3":0}
        for row,res in zip(rows,results,strict=True):
            if row["group"]!=group:continue
            counter["count"]+=1
            top=res.get("suggestions",[])
            ok=bool(top and row["expected"] is not None and top[0]["concept"]==row["expected"])
            if row["expected"] is not None and row["expected"] in {x["concept"] for x in top}:
                counter["correct_top3"]+=1
            if res["status"]=="candidate":counter["correct_top1_candidates" if ok else "wrong_candidates"]+=1
            else:counter["abstentions"]+=1
        metrics[group]=counter
    return metrics


def measure(fn,rows):
    values=[];ms=[]
    for r in rows:
        t=time.perf_counter_ns();values.append(fn(r));ms.append((time.perf_counter_ns()-t)/1e6)
    return values,{"median_ms":statistics.median(ms),"p95_ms":sorted(ms)[94]}


def run(model_dir):
    t=time.perf_counter();model=MiniLM(model_dir);load_seconds=time.perf_counter()-t
    rows=cases()
    deterministic,dt=measure(lambda r: resolve(r["contract"],r["path"],layer=r["layer"],kind=r["kind"]) if r["layer"] is not None else {"status":"unmapped","concept":None},rows)
    lex,lt=measure(lexical,rows)
    mini,mt=measure(lambda r:model.rank(r["path"],r["description"],r["layer"],r["kind"]),rows)
    # The integrated policy does not even run the model on an incompatible registered path;
    # candidate outputs are not accepted facts.
    fallback,ft=measure(lambda r: resolve_or_suggest(model,r["contract"],r["path"],r["description"],r["layer"],r["kind"]),rows)
    assert all(f.get("accepted_mapping") is None for f in fallback if f["status"]!="mapped")
    assert sum(f["status"]=="mapped" for f in fallback)==20
    direct={"correct_mappings":sum(d["status"]=="mapped" and d["concept"]==r["expected"] for d,r in zip(deterministic,rows)),
            "wrong_mappings":sum(d["status"]=="mapped" and d["concept"]!=r["expected"] for d,r in zip(deterministic,rows)),
            "unmapped_or_incompatible":sum(d["status"]!="mapped" for d in deterministic)}
    result={"cases":len(rows),"dataset":"author-written controlled labels, not independently authored or trained on",
            "model":"sentence-transformers/all-MiniLM-L6-v2@855bcf54d21334332f75db10bdd48970ff0ef547",
            "thresholds":{"cosine":.40,"margin":.04,"lexical_jaccard":.20,"lexical_margin":.05},
            "timing":{"deterministic":dt,"lexical":lt,"minilm":mt,"integrated_route":ft,"model_init_seconds":load_seconds},
            "registered_mapping":direct,"lexical":score(rows,lex),"minilm_standalone":score(rows,mini),
            "minilm_after_registry":score(rows,fallback),"accepted_unreviewed_mappings":0}
    out=Path(__file__).parent/"semantic-evidence";out.mkdir(exist_ok=True)
    (out/"cases.json").write_text(json.dumps(rows,indent=2,sort_keys=True)+"\n")
    (out/"predictions.json").write_text(json.dumps([{"case_id":i,"deterministic":d,"lexical":l,"minilm":m,"fallback":f} for i,(_r,d,l,m,f) in enumerate(zip(rows,deterministic,lex,mini,fallback,strict=True))],separators=(",",":"),sort_keys=True)+"\n")
    (out/"benchmark.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--model-dir",required=True)
    run(p.parse_args().model_dir)
