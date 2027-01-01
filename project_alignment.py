"""Evaluate explicit versioned goal criteria against verified source observations.

The goal contract is independent of the observation contract. It cannot grant
authority, infer intent, invent runtime evidence, or alter the LIM2 ledger.
"""
from pathlib import Path
from datetime import datetime,timezone,timedelta
import re
from project_config import (MAX_CONFIG,bounded_read,parse,strict_keys,name,clean_str,
                            TYPES,typed,field_key,hash_json,relative_path)
from project_report import pair

SCHEMA="lim-goals-v1"
MAX_CRITERIA=64
EVIDENCE={"declared_version_configuration","declared_local_configuration",
          "declared_package_metadata","declared_oci_descriptor",
          "observed_execution","observed_runtime","reported_external_evidence"}
RUNTIME_EVIDENCE={"observed_execution","observed_runtime"}
CONTEXT_FIELDS={"build":"observed/subject-build","surface":"observed/surface","protocol":"observed/protocol","comparator":"observed/comparator"}
OPERATORS={"equals","not_equals","at_least","at_most","contains_all","contains_none",
           "contains_keys","excludes_keys","map_contains"}

def load_goals(root,path):
    path=relative_path(Path(root).resolve(),path);doc=parse(bounded_read(path,MAX_CONFIG),yaml_allowed=True,yaml12=True)
    strict_keys(doc,{"schema","id","version","title","criteria"})
    if doc["schema"]!=SCHEMA:raise ValueError("unknown goal contract schema")
    name(doc["id"]);name(doc["version"])
    if not clean_str(doc["title"]):raise ValueError("goal title must be a short plain string")
    if not isinstance(doc["criteria"],list) or not 1<=len(doc["criteria"])<=MAX_CRITERIA:raise ValueError("goal criterion count")
    ids=set();normalized=[]
    for row in doc["criteria"]:
        keys={"id","label","source","field","value_type","operator","expected","required","evidence_kind"}
        strict_keys(row,keys,keys|{"required_context"})
        name(row["id"]);name(row["source"])
        if row["id"] in ids:raise ValueError("duplicate goal criterion")
        ids.add(row["id"])
        if not clean_str(row["label"]) or not isinstance(row["field"],str) or not re.fullmatch(r"(?:declared|observed|reported)/[A-Za-z0-9][A-Za-z0-9_.:/@+-]{0,127}",row["field"]):
            raise ValueError("invalid goal criterion label/field")
        name(row["field"].split("/",1)[1])
        typ=row["value_type"];op=row["operator"]
        if typ not in TYPES or op not in OPERATORS or type(row["required"]) is not bool or row["evidence_kind"] not in EVIDENCE:
            raise ValueError("invalid goal criterion contract")
        if row["evidence_kind"] in RUNTIME_EVIDENCE:
            ctx=row.get("required_context")
            strict_keys(ctx,set(CONTEXT_FIELDS))
            if not isinstance(ctx["build"],str) or not (ctx["build"]=="$batch_revision" or re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}",ctx["build"])):
                raise ValueError("runtime criterion requires exact subject identity")
            if not isinstance(ctx["comparator"],str) or not re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}",ctx["comparator"]):
                raise ValueError("runtime criterion requires exact comparator identity")
            if not clean_str(ctx["surface"]) or not clean_str(ctx["protocol"]):raise ValueError("runtime surface and protocol required")
        elif "required_context" in row:raise ValueError("runtime evidence context belongs only to execution/runtime criteria")
        # Expected values use exactly the same normalization as measured fields.
        if op in ("equals","not_equals"):
            expected=typed(row["expected"],typ)
        elif op in ("at_least","at_most"):
            if typ not in ("integer","number"):raise ValueError("numeric operator requires numeric field type")
            expected=typed(row["expected"],typ)
        elif op in ("contains_all","contains_none"):
            if typ!="string_set":raise ValueError("set operator requires string_set")
            expected=typed(row["expected"],"string_set")
            if not expected:raise ValueError("empty expected set")
        elif op in ("contains_keys","excludes_keys"):
            if typ!="string_map":raise ValueError("key operator requires string_map")
            expected=typed(row["expected"],"string_set")
            if not expected:raise ValueError("empty expected key set")
            if any(not clean_str(key) for key in expected):raise ValueError("invalid expected map key")
        else:
            if typ!="string_map":raise ValueError("map operator requires string_map")
            expected=typed(row["expected"],"string_map")
            if not expected:raise ValueError("empty expected map")
        if expected is None:raise ValueError("invalid expected goal value")
        normalized.append({**row,"expected":expected})
    if not any(r["required"] for r in normalized):raise ValueError("at least one required criterion is necessary")
    # Canonical criterion order is independent of a YAML author's ordering.
    doc={**doc,"criteria":sorted(normalized,key=lambda r:r["id"])}
    return doc,hash_json(doc)

def satisfies(value,criterion):
    expected=criterion["expected"];op=criterion["operator"]
    if op=="equals":return pair(expected,value)=="unchanged"
    if op=="not_equals":return pair(expected,value)=="changed"
    if op=="at_least":return value>=expected
    if op=="at_most":return value<=expected
    if op in ("contains_all","contains_keys"):return set(expected)<=set(value)
    if op in ("contains_none","excludes_keys"):return set(expected).isdisjoint(value)
    if op=="map_contains":return all(k in value and value[k]==v for k,v in expected.items())
    raise ValueError("unknown predicate")

def state_for(criterion,batch,source_contracts,evidence_by_source):
    sid=criterion["source"];field=criterion["field"]
    if sid not in source_contracts:return {"state":"unknown","reason":"source_not_configured","evidence":None}
    types=source_contracts[sid]
    if field not in types:return {"state":"unknown","reason":"field_not_configured","evidence":None}
    if types[field]!=criterion["value_type"]:return {"state":"unknown","reason":"field_type_mismatch","evidence":None}
    obs=batch["sources"][sid].get("observation")
    if obs is None:return {"state":"unknown","reason":"current_source_absent" if batch["sources"][sid]["status"]=="absent" else "current_source_unavailable","evidence":None}
    evidence=evidence_by_source.get((sid,obs["observation_id"]))
    if evidence is None:raise ValueError("verified LIM2 evidence missing")
    if (evidence["source_sha256"]!=obs["source_sha256"] or evidence["source_revision"]!=obs["source_revision"]
            or evidence["observed_at"]!=obs["observed_at"] or evidence["record_sha256"]!=batch["record_sha256"]
            or not isinstance(evidence["lim_id"],str) or not evidence["lim_id"].startswith("LIM2.")):
        raise ValueError("goal evidence reference mismatch")
    ref={**evidence,"evidence_kind":obs["evidence_kind"]}
    if obs["evidence_kind"]!=criterion["evidence_kind"]:
        return {"state":"unknown","reason":"wrong_evidence_kind","evidence":ref}
    if criterion["evidence_kind"] in RUNTIME_EVIDENCE:
        context=criterion["required_context"]
        for key,context_field in CONTEXT_FIELDS.items():
            expected=context[key]
            if key=="build" and expected=="$batch_revision":expected=batch.get("revision")
            if expected is None or types.get(context_field)!="string" or obs["fields"].get(context_field)!=expected:
                return {"state":"unknown","reason":"evidence_context_mismatch:"+key,"evidence":ref}
    value=obs["fields"].get(field)
    if value is None:return {"state":"unknown","reason":"field_unobserved","evidence":ref}
    if typed(value,criterion["value_type"])!=value:raise ValueError("noncanonical goal input")
    return {"state":"met" if satisfies(value,criterion) else "not_met","reason":"evaluated","observed":value,"evidence":ref}

def aggregate(criteria):
    counts={key:0 for key in ("met","not_met","unknown")}
    required=counts.copy()
    for c,r in criteria:
        counts[r["state"]]+=1
        if c["required"]:required[r["state"]]+=1
    # Known unmet necessary criterion is decisive; absent evidence never becomes green.
    status="not_supported" if required["not_met"] else "unknown" if required["unknown"] else "criteria_met"
    return {"status":status,"counts":counts,"required":required}

def evaluate_alignment(c,h,rows,report,goal,goal_sha,*,as_of=None):
    if not rows or len(rows)!=report["batches"] or h!=report["config_sha256"] or rows[-1]["record_sha256"]!=report["latest_batch_sha256"]:
        raise ValueError("verified batch report mismatch")
    if hash_json(goal)!=goal_sha:raise ValueError("goal fingerprint mismatch")
    sources={entry["id"]:{field_key(f):f["type"] for f in entry["registry"]["fields"]} for entry in c["sources"]}
    evidence={(s["id"],e["observation_id"]):e for s in report["sources"] for e in s["captures"]}
    latest=[];timeline=[];first=None
    for i,batch in enumerate(rows):
        if batch["config_sha256"]!=h:raise ValueError("goal observation contract mismatch")
        decisions=[(criterion,state_for(criterion,batch,sources,evidence)) for criterion in goal["criteria"]]
        summary=aggregate(decisions)
        timeline.append({"batch":i+1,"observed_at":batch["observed_at"],"record_sha256":batch["record_sha256"],"subject_revision":batch["revision"],**summary})
        if first is None:first={criterion["id"]:r["state"] for criterion,r in decisions}
        if i==len(rows)-1:
            for criterion,r in decisions:
                earlier=first[criterion["id"]]
                transition="unknown" if "unknown" in (earlier,r["state"]) else "unchanged" if earlier==r["state"] else "improved" if r["state"]=="met" else "regressed"
                latest.append({**criterion,**r,"baseline_state":earlier,"transition":transition})
    current=timeline[-1];stamp=datetime.fromisoformat(rows[-1]["observed_at"]);at=as_of or datetime.now(timezone.utc)
    cadence=c["frequency"];stale=cadence in ("hourly","daily") and at-stamp>timedelta(hours=1 if cadence=="hourly" else 24)
    return {"schema":"lim-alignment-report-v1","goal_id":goal["id"],"goal_version":goal["version"],"goal_title":goal["title"],
            "goal_sha256":goal_sha,"config_sha256":h,"latest_batch_sha256":rows[-1]["record_sha256"],
            "evaluated_at":at.isoformat(timespec="microseconds"),"observed_at":rows[-1]["observed_at"],"subject_revision":rows[-1]["revision"],
            "status":"unknown" if stale else current["status"],"captured_status":current["status"],
            "freshness":"stale" if stale else "captured_snapshot","counts":current["counts"],"required":current["required"],
            "criteria":latest,"timeline":timeline,
            "scope":"Only explicit criteria evaluated against their required evidence kind. Goal text is not interpreted; criteria met is not proof of overall goal achievement, causal benefit, actual runtime or unmeasured outcomes."}
