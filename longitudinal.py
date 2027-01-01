"""Conservative, field-level comparison of ordered, same-method observations.

A result describes observed history, not permanence, cause, or hidden system state.
"""
from datetime import datetime
import hashlib
import json
import sys
from drift import snapshot

MIN_OBSERVATIONS = 5


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def classify_history(values):
    """Five readings, no missing values. Classify the observed window, not the future."""
    if len(values) < 2 or any(v is None for v in values):
        return "unknown"
    if all(v == values[0] for v in values[1:]):
        return "stable"
    if len(values) < MIN_OBSERVATIONS:
        return "signal"
    runs = [values[0]]
    for value in values[1:]:
        if value != runs[-1]:
            runs.append(value)
    transitions = len(runs) - 1
    returns = sum(v in runs[:i] for i, v in enumerate(runs))
    if transitions >= 3 and returns:
        return "instability"
    if transitions >= 3 and not returns:
        return "progressive_drift"
    if runs[-1] == runs[0] and transitions == 2:
        return "temporary"
    if values[-1] != values[0] and values[-3:] == [values[-1]] * 3:
        return "structural_drift"
    return "signal"


def capture(trace, *, scope, method, observation_id, observed_at):
    return {"scope": scope, "method": method, "observation_id": observation_id,
            "observed_at": observed_at, "trace_sha256": digest(trace), "trace": trace}


def validate(observations):
    if not isinstance(observations, list) or not observations:
        return False
    try:
        scopes = {(o["scope"], o["method"]) for o in observations}
        ids = [o["observation_id"] for o in observations]
        stamps = [datetime.fromisoformat(o["observed_at"]) for o in observations]
        return (len(scopes) == 1 and all(isinstance(v, str) and v for v in next(iter(scopes)))
                and all(isinstance(i, str) and i for i in ids) and len(ids) == len(set(ids))
                and all(s.utcoffset() is not None for s in stamps)
                and all(a < b for a,b in zip(stamps,stamps[1:]))
                and all(o["trace_sha256"] == digest(o["trace"]) for o in observations))
    except (ValueError, KeyError, TypeError, AttributeError):
        return False


def assess_series(observations):
    if not validate(observations):
        return {"status": "incomparable", "alignment": "unknown"}
    traces = [o["trace"] for o in observations]
    try:
        if len({t["mission"]["id"] for t in traces}) != 1:
            return {"status": "incomparable", "alignment": "unknown"}
        samples = [snapshot(t) for t in traces]
    except (ValueError, KeyError, TypeError, AttributeError):
        return {"status": "incomplete", "alignment": "unknown"}
    if any(fields.keys() != samples[0][0].keys() for fields, _ in samples):
        return {"status": "incomparable", "alignment": "unknown"}
    states = {}
    for key in sorted(samples[0][0]):
        values = [fields[key] for fields, _ in samples]
        if key.startswith("worker/"):
            seen = set()
            for i, (_, runs) in enumerate(samples):
                current = runs[key]
                if not current or not all(isinstance(r,str) and r for r in current) or seen.intersection(current):
                    values[i] = None
                seen.update(current)
        states[key] = {"state": classify_history(values),
                       "layer": "observed_execution" if key.startswith("worker/") else "declared_configuration",
                       "observed": sum(v is not None for v in values)}
    return {"status":"observed", "observations":len(samples), "fields":states, "alignment":"unknown"}


if __name__ == "__main__":
    for line in sys.stdin:
        try:
            print(json.dumps(assess_series(json.loads(line)), sort_keys=True))
        except (ValueError, TypeError):
            print(json.dumps({"status":"invalid_input","alignment":"unknown"}))
