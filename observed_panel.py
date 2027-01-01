"""Domain-neutral public-interface measurement adapter. No source or backend access."""
from datetime import datetime
import json
import sys
from longitudinal import classify_history, digest


def assess_panel(rows):
    if not isinstance(rows,list) or not rows:
        return {"status":"incomparable"}
    try:
        scopes={(r["scope"],r["method"]) for r in rows}
        ids=[r["id"] for r in rows]
        times=[datetime.fromisoformat(r["at"]) for r in rows]
        valid=(len(scopes)==1 and all(isinstance(v,str) and v for v in next(iter(scopes)))
               and all(isinstance(i,str) and i for i in ids) and len(ids)==len(set(ids))
               and all(t.utcoffset() is not None for t in times)
               and all(a<b for a,b in zip(times,times[1:]))
               and all(isinstance(r["fields"],dict) and r["receipt_sha256"]==digest(r["fields"]) for r in rows))
        if not valid:
            return {"status":"incomparable"}
        keys=sorted(set().union(*(r["fields"] for r in rows)))
        return {"status":"observed","observations":len(rows),
                "fields":{k:classify_history([r["fields"].get(k) for r in rows]) for k in keys},
                "scope":"visible_interface_only","backend":"unknown","alignment":"unknown"}
    except (ValueError,TypeError,KeyError,AttributeError):
        return {"status":"incomparable"}


if __name__=="__main__":
    for line in sys.stdin:
        print(json.dumps(assess_panel(json.loads(line)),sort_keys=True))
