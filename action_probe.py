"""Read local GitHub Action manifests in release order. Requires PyYAML."""
import sys
import yaml
from pathlib import Path
from drift import classify

def check(paths):
    rows = [yaml.safe_load(Path(p).read_bytes())["runs"] for p in paths]
    if len(rows)<3:
        raise ValueError("need baseline and two later releases")
    for field in ("using","main","post"):
        values = [r.get(field) for r in rows]
        print(field,values,[classify(values[0],x,y) for x,y in zip(values[1:],values[2:])])

if __name__=="__main__":
    check(sys.argv[1:])
