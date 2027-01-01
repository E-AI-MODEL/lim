"""Configure, capture and compare a project without writing adapter code."""
import argparse
import json
from pathlib import Path
import sys
import shutil
from project_config import load_config,project_fields,relative_path,canonical
from project_adapters import get_adapter,prior_tag,commit,GitAdapter
from project_store import append,capture_record,verify_ledger,replay
from project_report import make_report,markdown

def init(template,target):
    root=Path(__file__).parent/"templates"/template
    target=Path(target);target.mkdir(parents=True,exist_ok=True)
    for p in root.iterdir():
        out=target/p.name
        if out.exists() or out.is_symlink():raise ValueError("template file exists: "+p.name)
    ignore=target/".gitignore"
    if ignore.is_symlink():raise ValueError("refusing symlink .gitignore")
    prior=ignore.read_text() if ignore.exists() else ""
    if len(prior)>64000:raise ValueError("oversized .gitignore")
    for p in root.iterdir():shutil.copyfile(p,target/p.name)
    if ".lim/" not in prior.splitlines():
        with ignore.open("a",encoding="utf-8") as f:f.write(("\n" if prior and not prior.endswith("\n") else "")+".lim/\n")

def load(path):
    root,c,digest=load_config(path);a=get_adapter(c["source"])
    return root,c,digest,a

def local_output(root,value):
    return relative_path(root,value,exist=False)

def capture(path,ledger,ref=None):
    root,c,h,a=load(path);source=a.capture(root,c["source"],ref)
    fields=project_fields(source.document,c["registry"])
    return append(local_output(root,ledger),h,capture_record(c,h,a,source,fields))

def generate_report(path,ledger,out):
    root,c,h,a=load(path);rows=verify_ledger(local_output(root,ledger),h)
    # The ledger is the single durable store. Replay vectors in memory; report
    # exports carry identifiers/digests, not another database.
    result=make_report(c,h,rows)
    dest=local_output(root,out);dest.mkdir(parents=True,exist_ok=True)
    for filename,value in [("report.json",json.dumps(result,indent=2,ensure_ascii=False,sort_keys=True)+"\n"),("report.md",markdown(result))]:
        target=dest/filename
        if target.is_symlink():raise ValueError("report output may not be a symlink")
        import tempfile,os
        with tempfile.NamedTemporaryFile(dir=dest,delete=False,mode="w",encoding="utf-8") as f:
            f.write(value);temp=Path(f.name)
        os.replace(temp,target)
    return result

def release(path,ledger,out,current,previous=None):
    root,c,h,a=load(path)
    if not isinstance(a,GitAdapter) or c["frequency"]!="release":raise ValueError("release comparison requires Git adapter and release frequency")
    dest=local_output(root,ledger)
    if dest.exists():raise ValueError("release comparison needs a fresh ledger")
    current=commit(root,current)
    if previous is None:previous,_=prior_tag(root,current)
    else:previous=commit(root,previous)
    if previous==current:raise ValueError("previous and current commit must differ")
    from project_adapters import git
    # First release is a single baseline capture; never invent a predecessor.
    if previous is not None:
        git(root,"merge-base","--is-ancestor",previous,current)
        capture(path,ledger,previous)
    capture(path,ledger,current)
    return generate_report(path,ledger,out)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    i=sub.add_parser("init");i.add_argument("--template",choices=("github-release","configuration","audit"),required=True);i.add_argument("--directory",default=".")
    for cmd in ("capture","report","verify","release"):
        x=sub.add_parser(cmd);x.add_argument("--config",default="lim.yaml");x.add_argument("--ledger",default=".lim/observations.jsonl")
        if cmd=="capture":x.add_argument("--ref")
        if cmd in ("report","release"):x.add_argument("--out",default=".lim/report")
        if cmd=="release":x.add_argument("--current",required=True);x.add_argument("--previous")
    args=p.parse_args()
    try:
        if args.command=="init":
            init(args.template,args.directory);print("Created reviewed project template in "+args.directory)
        elif args.command=="capture":
            r=capture(args.config,args.ledger,args.ref);print(json.dumps({"observation_id":r["observation_id"],"source_sha256":r["source_sha256"],"observed_at":r["observed_at"]}))
        elif args.command=="report":
            r=generate_report(args.config,args.ledger,args.out);print(json.dumps(r["summary"],sort_keys=True))
        elif args.command=="release":
            r=release(args.config,args.ledger,args.out,args.current,args.previous);print(json.dumps(r["summary"],sort_keys=True))
        else:
            root,c,h,a=load(args.config);rows=verify_ledger(local_output(root,args.ledger),h);codes=replay(rows)
            if rows:make_report(c,h,rows,codes=codes)
            print(json.dumps({"verified_records":len(rows),"replayed_records":len(codes)}))
    except (ValueError,OSError,TypeError,KeyError,RuntimeError) as e:
        print("LIM project: "+str(e),file=sys.stderr);raise SystemExit(2)
