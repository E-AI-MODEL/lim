"""Offline research checks. Python 3.11+. Inputs must share scope and method."""
import json
import re
import sys
from pathlib import Path


def project(trace):
    if trace["schema"] != "eai-mission-trace-v1":
        raise ValueError("unexpected schema")
    tasks, events, counts = trace["tasks"], trace["events"], trace["counts"]
    keys = {t["id"] for t in tasks}
    if not keys or len(keys) != len(tasks) or counts["tasks"] != len(tasks):
        raise ValueError("invalid tasks")
    plan, workers, sources = {}, {}, {}
    for t in tasks:
        key = t["id"]
        plan[key] = (t["taskKind"], t["effect"], sorted(t["dependsOn"]))
        sources[key] = t.get("inputSource")
        workers[key] = sorted({(x["workerId"], x["workerVersion"], x["adapterId"])
                               for x in t["attempts"]})
    seq = [e["sequence"] for e in events]
    complete = (trace["eventsTruncated"] is False and len(events) > 0
                and len(events) == counts["events"] == counts["returnedEvents"]
                and seq == sorted(set(seq))
                and counts["attempts"] == sum(len(t["attempts"]) for t in tasks))
    route = [(e["type"], e.get("taskId"), e["actor"]["kind"]) for e in events]
    return plan, workers, sources, route if complete else None


def compare(old, new):
    a, w, s, r = project(old)
    b, x, t, q = project(new)
    if a.keys() != b.keys():
        return {"status": "unmatched_tasks"}
    def diff(left, right):
        return "changed" if left != right else "same"
    def fields(left, right):
        return {k: diff(left[k], right[k]) if left[k] and right[k] else "unknown"
                for k in sorted(left)}
    return {"plan": diff(a, b), "workers": fields(w, x), "input_sources": fields(s, t),
            "route": diff(r, q) if r and q else "unknown", "alignment": "unknown"}


def copilot(before, after, guide):
    # Narrow wording probe for the three reviewed documents. No semantic inference.
    def found(page):
        return any(all(re.search(p, line, re.I) for p in
                       [r"\bJira\b", r"\bLinear\b", "only support creating a pull request directly"])
                   for line in page.splitlines())
    return {"wording": list(map(found, (before, after, guide))), "runtime": "unknown"}


if __name__ == "__main__":
    mode, *files = sys.argv[1:]
    data = [Path(p).read_text(encoding="utf-8") for p in files]
    if mode == "trace":
        result = compare(*map(json.loads, data))
    elif mode == "copilot":
        result = copilot(*data)
    else:
        raise SystemExit("use trace OLD NEW or copilot BEFORE AFTER GUIDE")
    print(json.dumps(result, sort_keys=True))
