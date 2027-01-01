"""Reconcile completed control actions with separately collected UI readings."""
import argparse
import json
from pathlib import Path
from project_config import bounded_read, hash_json, parse, name
from .observe import inspect
from .route import evaluate

SCHEMA = "lim-crosscheck-v1"


def check(contract, policy, channels):
    """Policy comes from the reviewer, never infer independence from channel names."""
    evaluate(contract, None)
    if not isinstance(policy,dict) or policy.get("schema")!=SCHEMA:
        raise ValueError("invalid crosscheck policy")
    name(policy["run"])
    expected = policy["sources"]
    if not isinstance(expected,dict) or not 2 <= len(expected) <= 16:
        raise ValueError("need 2 to 16 reviewed sources")
    result = dict(scope="reported_ui_only",route="unknown",internal_effect="unknown",
                  policy_sha256=hash_json(policy),contract_sha256=hash_json(contract),
                  sources={},excluded=[],recovered=[])
    def stop(reason):
        return dict(result,reason=reason)
    if policy["contract_sha256"]!=hash_json(contract):
        return stop("contract_mismatch")
    if not isinstance(channels,dict) or set(channels)-set(expected):
        return stop("unreviewed_channel")
    collectors = set()
    for source,spec in expected.items():
        name(source)
        if set(spec)!={"role","collector","origin"} or spec["role"] not in ("action","display"):
            raise ValueError("invalid source policy")
        for field in ("collector","origin"):
            name(spec[field])
        if spec["collector"] in collectors:
            return stop("shared_collector")
        collectors.add(spec["collector"])
    actions = [s for s,p in expected.items() if p["role"]=="action"]
    if len(actions)!=1:
        return stop("need_one_action_log")
    action = actions[0]
    if any(p["origin"]==expected[action]["origin"] for s,p in expected.items() if s!=action):
        return stop("shared_origin")
    sequences = {}
    for source in expected:
        data = channels.get(source)
        if data is None:
            result["sources"][source]={"reason":"absent"}
            result["excluded"].append(source)
            continue
        stream = data["stream"]
        if stream["run"]!=policy["run"]+"/"+source or stream["id"]!=contract["id"]:
            return stop("source_scope_mismatch")
        status = inspect(contract,stream,data.get("receipt"))
        result["sources"][source]=status
        if not status["sufficient"]:
            result["excluded"].append(source)
            continue
        sequences[source]=[e["state"] for e in stream["events"] if e["kind"]!="move"]
    if action not in sequences:
        return stop("action_unverified")
    reference = sequences.pop(action)
    def subset(seq):
        remaining=iter(reference)
        return all(s in remaining for s in seq)
    conflicts=[s for s,seq in sequences.items() if not subset(seq)]
    if conflicts:
        return dict(result,reason="contradiction",conflicts=conflicts)
    witnesses=[s for s,seq in sequences.items() if seq==reference]
    if not witnesses:
        return stop("no_complete_display_witness")
    result["witnesses"]=witnesses
    result["recovered"]=[s for s in sequences if s not in witnesses]
    # No interpolation, no vote and no substitution of expected values.
    state=result["sources"][witnesses[0]]["route"]
    return dict(result,route=state,reason="corroborated_with_gap" if result["recovered"]
                or result["excluded"] else "corroborated")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ("contract","policy","channels"):
        parser.add_argument(key,type=Path)
    args=parser.parse_args()
    try:
        result=check(*(parse(bounded_read(p)) for p in (args.contract,args.policy,args.channels)))
    except (ValueError,TypeError,KeyError,OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(result,sort_keys=True))
    raise SystemExit({"met":0,"not_met":1,"unknown":3}[result["route"]])
