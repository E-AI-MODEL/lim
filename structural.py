"""Screen comparable completed attempts separately from transient routing."""
from lim import compare


def screen(a, b):
    observed = compare(a,b)
    if "status" in observed:
        return observed
    result = {"plan":observed["plan"], "input_sources":observed["input_sources"],
              "route":observed["route"], "observed_workers":observed["workers"]}
    def delta(x,y):
        if not x or not y:
            return "unknown"
        return "changed" if x != y else "same"
    result["preference"] = delta(*(t["mission"].get("executionPreference") for t in (a,b)))
    def completed(t):
        return {task["id"]: sorted({(x["workerId"], x["workerVersion"], x["adapterId"])
                for x in task["attempts"] if x["status"]=="completed"}) for task in t["tasks"]}
    left,right=completed(a),completed(b)
    result["workers"]={k:delta(left[k],right[k]) for k in sorted(left)}
    result["alignment"]="unknown"
    return result
