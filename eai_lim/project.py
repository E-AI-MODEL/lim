"""Configure, capture and compare a project without writing adapter code."""
import argparse
import json
from pathlib import Path
import sys
import shutil
from project_config import load_config,project_fields,relative_path,canonical
from project_adapters import get_adapter,prior_tag,release_commit,GitAdapter
from project_store import append,capture_record,verify_ledger,replay
from project_report import make_report,markdown
from project_config import parse,bounded_read,MAX_CONFIG
from project_multi import load_multi, capture_multi, generate_multi, release_multi, verified_batches, report_multi, draft_config, approve_config

def is_multi(path):
    return parse(bounded_read(Path(path),MAX_CONFIG),yaml_allowed=True).get('schema')=='lim-project-v2'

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
    if is_multi(path):return capture_multi(path,ledger,ref)
    root,c,h,a=load(path);source=a.capture(root,c["source"],ref)
    fields=project_fields(source.document,c["registry"])
    return append(local_output(root,ledger),h,capture_record(c,h,a,source,fields))

def generate_report(path,ledger,out,goals=None):
    if is_multi(path):return generate_multi(path,ledger,out,goals)
    if goals is not None:raise ValueError("goal contracts require a lim-project-v2 configuration")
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

def release(path,ledger,out,current,previous=None,goals=None):
    if is_multi(path):return release_multi(path,ledger,out,current,previous,goals)
    if goals is not None:raise ValueError("goal contracts require a lim-project-v2 configuration")
    root,c,h,a=load(path)
    if not isinstance(a,GitAdapter) or c["frequency"]!="release":raise ValueError("release comparison requires Git adapter and release frequency")
    dest=local_output(root,ledger)
    if dest.exists():raise ValueError("release needs a fresh ledger; remove "+str(ledger)+" or choose another path with --ledger")
    current=release_commit(root,current)
    if previous is None:previous,_=prior_tag(root,current)
    else:previous=release_commit(root,previous)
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
    i=sub.add_parser("init");group=i.add_mutually_exclusive_group(required=True);group.add_argument("--template",choices=("github-release","configuration","audit"));group.add_argument("--detect",action="store_true");group.add_argument("--approve",action="store_true");i.add_argument("--directory",default=".");i.add_argument("--local",action="store_true",help="Propose local manifest sources instead of committed Git sources")
    for cmd in ("capture","report","verify","release"):
        x=sub.add_parser(cmd);x.add_argument("--config",default="lim.yaml");x.add_argument("--ledger",default=".lim/observations.jsonl")
        if cmd=="capture":x.add_argument("--ref")
        if cmd in ("report","release"):x.add_argument("--out",default=".lim/report")
        if cmd in ("report","release","verify"):x.add_argument("--goals",help="Explicit reviewed goal contract relative to the project root (v2 only)")
        if cmd=="release":x.add_argument("--current",required=True);x.add_argument("--previous")
    args=p.parse_args()
    try:
        if args.command!="init" and not Path(args.config).is_file():
            raise ValueError("no configuration at "+args.config+"; run project init --detect, review lim.proposed.json, then run project init --approve")
        if args.command=="init":
            if args.detect:
                skipped=[]
                print("Review proposed sources, then run project init --approve:",draft_config(args.directory,"file" if args.local else "git",skipped))
                for p in skipped:print("Skipped, unsupported filename: "+json.dumps(p),file=sys.stderr)
                # Explicit approval is a separate operator action; no captures or overwrite.
            elif args.approve:
                print("Approved configuration:",approve_config(args.directory))
            else:
                init(args.template,args.directory);print("Created project template in "+args.directory)
        elif args.command=="capture":
            r=capture(args.config,args.ledger,args.ref);print(json.dumps({"batch_sha256":r["record_sha256"],"observed_at":r["observed_at"],"sources":{k:v["status"] for k,v in r["sources"].items()}} if "sources" in r else {"observation_id":r["observation_id"],"source_sha256":r["source_sha256"],"observed_at":r["observed_at"]}))
        elif args.command=="report":
            r=generate_report(args.config,args.ledger,args.out,args.goals);print(json.dumps(r.get("summary",{"files":{k:len(r.get("file_changes",{}).get(k,[])) for k in ("added","removed")},"sources":{s["id"]:s["status"] for s in r.get("sources",[])},"alignment":r.get("alignment",{}).get("status","not_assessed")}),sort_keys=True))
        elif args.command=="release":
            r=release(args.config,args.ledger,args.out,args.current,args.previous,args.goals);print(json.dumps(r.get("summary",{"files":{k:len(r.get("file_changes",{}).get(k,[])) for k in ("added","removed")},"sources":{s["id"]:s["status"] for s in r.get("sources",[])},"alignment":r.get("alignment",{}).get("status","not_assessed")}),sort_keys=True))
        else:
            if is_multi(args.config):
                root,c,h=load_multi(args.config);rows=verified_batches(local_output(root,args.ledger),c,h)
                if not rows:raise ValueError("nothing to verify: no observations in "+args.ledger)
                result=report_multi(c,h,rows)
                status="not_assessed"
                if args.goals is not None:
                    from project_alignment import load_goals,evaluate_alignment
                    contract,goal_sha=load_goals(root,args.goals)
                    status=evaluate_alignment(c,h,rows,result,contract,goal_sha)["status"]
                print(json.dumps({"verified_batches":len(rows),"replayed_records":sum(v["status"]=="captured" for r in rows for v in r["sources"].values()),"alignment":status}));return
            if args.goals is not None:raise ValueError("goal contracts require a lim-project-v2 configuration")
            root,c,h,a=load(args.config);rows=verify_ledger(local_output(root,args.ledger),h);codes=replay(rows)
            if not rows:raise ValueError("nothing to verify: no observations in "+args.ledger)
            make_report(c,h,rows,codes=codes)
            print(json.dumps({"verified_records":len(rows),"replayed_records":len(codes)}))
    except (ValueError,OSError,TypeError,KeyError,RuntimeError) as e:
        print("LIM project: "+str(e),file=sys.stderr);raise SystemExit(2)
