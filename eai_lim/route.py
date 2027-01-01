"""Check an ordered UI trace against a separate, versioned route contract."""
import argparse
import json
from pathlib import Path
from project_config import parse, bounded_read, hash_json, name
from project_alignment import satisfies


def valid(value):
    return isinstance(value,str) and 0 < len(value.strip()) <= 256


def evaluate(contract, trace):
    result = {"scope":"reported_ui_only","route":"unknown","internal_effect":"unknown"}
    if contract is None:
        return dict(result,reason="no_contract")
    if not isinstance(contract,dict) or set(contract)!={"schema","id","steps"} or contract["schema"]!="lim-route-v1":
        raise ValueError("invalid route contract")
    name(contract["id"])
    steps = contract["steps"]
    if not isinstance(steps,list) or not 2 <= len(steps) <= 64:
        raise ValueError("expected 2 to 64 ordered steps")
    for step in steps:
        if not isinstance(step,dict) or set(step)!={"action","state"} or not all(map(valid,step.values())):
            raise ValueError("each step requires an action and state")
    result.update(contract_sha256=hash_json(contract), trace_sha256=hash_json(trace))
    if not isinstance(trace,dict) or trace.get("id") != contract["id"]:
        return dict(result,reason="different_protocol")
    observed = trace.get("steps")
    if not isinstance(observed,list) or trace.get("complete") is not True:
        return dict(result,reason="incomplete_trace")
    if len(observed)!=len(steps):
        return dict(result,route="not_met",reason="step_count")
    failures, missing = [], []
    for i,(expected,actual) in enumerate(zip(steps,observed),1):
        for key in ("action","state"):
            value = actual.get(key) if isinstance(actual,dict) else None
            if not valid(value):
                missing.append([i,key])
            elif not satisfies(value,{"operator":"equals","expected":expected[key]}):
                failures.append([i,key])
    state = "not_met" if failures else "unknown" if missing else "met"
    return dict(result,route=state,mismatches=failures,missing=missing)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("contract",type=Path)
    parser.add_argument("trace",type=Path)
    args = parser.parse_args()
    try:
        result = evaluate(parse(bounded_read(args.contract)),parse(bounded_read(args.trace)))
    except (ValueError,OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(result,sort_keys=True))
    raise SystemExit({"met":0,"not_met":1,"unknown":3}[result["route"]])
