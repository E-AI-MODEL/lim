"""One ordered JSON array per line. A pattern describes the observed window."""
import json
import sys
from itertools import groupby
from drift import snapshot


def pattern(values):
    if len(values) < 2 or any(x is None for x in values):
        return "unknown"
    keys = [json.dumps(x, sort_keys=True, allow_nan=False) for x in values]
    changes = [x for x, _ in groupby(keys)]
    if len(changes) == 1:
        return "stable"
    if len(changes) >= 4 and len(set(changes[-4:])) < 4:
        return "unstable"
    if len(changes) >= 3 and len(set(changes[-3:])) == 3:
        return "progressive"
    if keys[-1] == keys[0]:
        return "reverted"
    return "structural" if keys[-2] == keys[-1] else "signal"


def observe(rows):
    if not rows:
        return {"status":"unknown"}
    scopes = [r.get("scope") for r in rows]
    ids = [r.get("id") for r in rows]
    if not all(isinstance(s,str) and s.strip() for s in scopes+ids) or len(set(scopes)) != 1:
        return {"status":"incomparable"}
    if len(set(ids)) != len(ids):
        return {"status":"duplicate"}
    fields = [r["fields"] for r in rows]
    names = sorted(set().union(*fields))
    return {"fields":{k:pattern([f.get(k) for f in fields]) for k in names}}


def missions(traces):
    rows, seen = [], {}
    for i, t in enumerate(traces):
        fields, runs = snapshot(t)
        for k, ids in runs.items():
            previous = seen.setdefault(k,set())
            if not all(ids) or previous.intersection(ids):
                fields[k] = None
            previous.update(ids)
        rows.append(dict(scope=t["mission"]["id"],id=str(i),fields=fields))
    return observe(rows)


if __name__ == "__main__":
    for line in sys.stdin:
        try:
            rows = json.loads(line)
            result = missions(rows) if sys.argv[1:] == ["missions"] else observe(rows)
        except (ValueError,TypeError,KeyError,AttributeError):
            result = {"status":"incomplete"}
        print(json.dumps(result,sort_keys=True))
