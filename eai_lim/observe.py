"""Reconcile an ordered event stream against a separately retained source receipt."""
import argparse
import json
from pathlib import Path
from project_config import bounded_read, hash_json, parse
from .route import evaluate, valid

SCHEMA = "lim-observation-v1"


def check_stream(stream):
    if not isinstance(stream, dict) or set(stream) != {"schema","id","run","complete","events"}:
        raise ValueError("invalid observation fields")
    if stream["schema"] != SCHEMA or not valid(stream["id"]) or not valid(stream["run"]):
        raise ValueError("invalid observation identity")
    if type(stream["complete"]) is not bool or not isinstance(stream["events"], list):
        raise ValueError("invalid completeness or events")
    for event in stream["events"]:
        if not isinstance(event, dict) or set(event) != {"seq","kind","state"}:
            raise ValueError("invalid event fields")
        if type(event["seq"]) is not int or event["seq"] < 1:
            raise ValueError("invalid sequence")
        if event["kind"] not in ("selection","move","confirm","unresolved"):
            raise ValueError("unsupported event kind")
        if event["state"] is not None and not valid(event["state"]):
            raise ValueError("invalid state")


def seal(stream):
    check_stream(stream)
    header = {k:v for k,v in stream.items() if k != "events"}
    prior = hash_json(header)
    chain = []
    for event in stream["events"]:
        prior = hash_json([prior,event])
        chain.append(prior)
    return dict(header,chain=chain)


def inspect(contract, stream, receipt):
    local = seal(stream)
    result = dict(scope="reported_ui_only", route="unknown", internal_effect="unknown",
                  integrity="unknown", sufficient=False, observed=len(stream["events"]),
                  contract_sha256=hash_json(contract), trace_sha256=hash_json(stream))
    def stop(reason):
        return dict(result,reason=reason)
    if not isinstance(receipt,dict) or not isinstance(receipt.get("chain"),list):
        return stop("no_receipt")
    result.update(receipt_sha256=hash_json(receipt), recorded=len(receipt["chain"]))
    if any(receipt.get(k)!=local[k] for k in ("schema","id","run")):
        return stop("receipt_scope")
    if hash_json(local)!=hash_json(receipt):
        result["integrity"]="mismatch"
        index = next((i for i,(a,b) in enumerate(zip(local["chain"],receipt["chain"])) if a!=b),
                     min(len(local["chain"]),len(receipt["chain"])))
        result["first_difference"]=index+1
        return stop("handoff_mismatch")
    if any(e["seq"]!=i for i,e in enumerate(stream["events"],1)):
        result["integrity"]="gap"
        return stop("sequence_gap")
    result["integrity"]="matches_receipt"
    if not stream["complete"] or not stream["events"]:
        return stop("incomplete_capture")
    if not isinstance(contract,dict) or contract.get("id")!=stream["id"]:
        return stop("protocol_mismatch")
    evaluate(contract, None)  # Validate even if reconstruction later abstains.
    if any(s["action"]!="select" for s in contract["steps"]):
        return stop("unsupported_action")
    steps = []
    pending = None
    for event in stream["events"]:
        kind, state = event["kind"],event["state"]
        if state is None or kind=="unresolved":
            return stop("ambiguous_event")
        if kind=="move":
            pending = state
            continue
        if pending is not None and (kind!="confirm" or pending!=state):
            return stop("conflicting_boundary")
        pending = None
        steps.append(dict(action="select",state=state))
    if pending is not None:
        return stop("unconfirmed_movement")
    comparison = evaluate(contract,dict(id=stream["id"],complete=True,steps=steps))
    return dict(result,route=comparison["route"],sufficient=True,decisions=len(steps),
                reason=comparison.get("reason","compared"),mismatches=comparison.get("mismatches",[]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stream",type=Path)
    parser.add_argument("--seal",action="store_true")
    parser.add_argument("--contract",type=Path)
    parser.add_argument("--receipt",type=Path)
    args = parser.parse_args()
    def read(path):
        return parse(bounded_read(path))
    try:
        stream = read(args.stream)
        if args.seal:
            if args.contract or args.receipt:
                parser.error("seal only the source stream")
            print(json.dumps(seal(stream),sort_keys=True))
            return
        if not args.contract:
            parser.error("--contract required")
        result = inspect(read(args.contract),stream,read(args.receipt) if args.receipt else None)
    except (ValueError,OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(result,sort_keys=True))
    raise SystemExit({"met":0,"not_met":1,"unknown":3}[result["route"]])
