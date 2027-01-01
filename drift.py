"""Ordered observations of one scope. Missing data never confirms a change."""
import json
import sys
from lim import project


def classify(before, current, follow=None):
    if before is None or current is None:
        return "unknown"
    if before == current:
        return "same"
    if follow is None:
        return "signal"
    if follow == current:
        return "repeated"
    return "reverted" if follow == before else "variable"


def snapshot(trace):
    plan, _, sources, route = project(trace)
    if route is None:
        raise ValueError("incomplete event history")
    fields = {"preference": trace["mission"].get("executionPreference") or None}
    runs = {}
    for task in trace["tasks"]:
        key = task["id"]
        fields["plan/"+key] = plan[key]
        fields["source/"+key] = sources[key] or None
        ids = task.get("evidenceAtomIds")
        fields["evidence/"+key] = (sorted(set(ids)) if isinstance(ids, list)
                                    and all(isinstance(i,str) and i for i in ids) else None)
        done = [a for a in task["attempts"] if a["status"] == "completed"]
        name = "worker/"+key
        runs[name] = {a["runId"] for a in done}
        fields[name] = sorted({(a["workerId"], a["workerVersion"], a["adapterId"])
                               for a in done}) or None
    return fields, runs


def assess(before, current, follow=None):
    traces = [before, current] + ([] if follow is None else [follow])
    try:
        if len({t["mission"]["id"] for t in traces}) != 1:
            return {"status": "incomparable"}
        samples = [snapshot(t) for t in traces]
    except (ValueError, KeyError, TypeError):
        return {"status": "incomplete"}
    if any(fields.keys() != samples[0][0].keys() for fields, _ in samples):
        return {"status": "incomparable"}
    states = {}
    for key in samples[0][0]:
        values = [fields[key] for fields, _ in samples]
        if key.startswith("worker/"):
            seen = set()
            for i, (_, runs) in enumerate(samples):
                if not all(runs[key]) or seen.intersection(runs[key]):
                    values[i] = None
                seen.update(runs[key])
        states[key] = classify(*values)
    declared = [k for k,v in states.items() if not k.startswith("worker/")
                and v in ("signal","repeated")]
    repeated = [k for k,v in states.items() if v == "repeated"]
    return {"declared_changes": sorted(declared), "repeated": sorted(repeated),
            "fields": states, "alignment": "unknown"}


if __name__ == "__main__":
    for line in sys.stdin:
        print(json.dumps(assess(*json.loads(line)), sort_keys=True))
