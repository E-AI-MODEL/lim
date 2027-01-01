"""Version 2 project contract: one chained batch ledger with source-scoped LIM2 observations."""
from datetime import datetime, timezone, timedelta
from pathlib import Path
import json
import os
import re
import tempfile
from project_config import (MAX_CONFIG,bounded_read,parse,strict_keys,name,registry,relative_path,
                            field_key,typed,project_fields,canonical,hash_json)
from project_adapters import get_adapter,commit,release_commit,prior_tag,git,git_absent,Capture,git_project_path
from project_store import capture_record, replay, now, ZERO, MAX_LEDGER, MAX_RECORDS
from project_report import pair
from longitudinal import classify_history
from project_manifests import detected,inventory,valid_inventory

SCHEMA="lim-project-v2"
BATCH="lim-project-batch-v1"
HEX=re.compile(r"[0-9a-f]{64}\Z")
MAX_SOURCES=32
MAX_BATCH=2_000_000

def load_multi(path):
    path=Path(path).resolve();root=path.parent
    c=parse(bounded_read(path,MAX_CONFIG),yaml_allowed=True)
    strict_keys(c,{"schema","project","frequency","sources"})
    if c["schema"]!=SCHEMA:raise ValueError("unknown multi-project schema")
    name(c["project"])
    if c["frequency"] not in ("manual","hourly","daily","release"):raise ValueError("invalid frequency")
    if not isinstance(c["sources"],list) or not 1<=len(c["sources"])<=MAX_SOURCES:raise ValueError("source count limit")
    ids=set();locators=set();configs=[]
    for entry in c["sources"]:
        strict_keys(entry,{"id","source","registry"},{"id","source","registry","baseline"})
        sid=name(entry["id"])
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,62}",sid) or sid in ids:raise ValueError("duplicate or invalid source id")
        ids.add(sid)
        src=entry["source"]
        if not isinstance(src,dict):raise ValueError("invalid source")
        adapter=get_adapter(src)
        loc=hash_json(src)
        if loc in locators:raise ValueError("duplicate source contract; combine selected fields in a single registry")
        locators.add(loc)
        if c["frequency"]=="release" and src["adapter"] not in ("git","git-manifest"):raise ValueError("release series requires Git sources")
        reg=entry["registry"]
        if isinstance(reg,str):reg=parse(bounded_read(relative_path(root,reg),MAX_CONFIG),yaml_allowed=True)
        reg=registry(reg)
        if reg["adapter"]!=src["adapter"]:raise ValueError("registry not scoped to source adapter")
        b=entry.get("baseline",{"mode":"first_capture"})
        if not isinstance(b,dict):raise ValueError("invalid baseline")
        if b.get("mode")=="first_capture":strict_keys(b,{"mode"})
        elif b.get("mode")=="expectations":
            strict_keys(b,{"mode","values"});fields={field_key(f):f["type"] for f in reg["fields"]}
            if not isinstance(b["values"],dict) or not b["values"] or set(b["values"])-set(fields):raise ValueError("invalid expected fields")
            vals={k:typed(v,fields[k]) for k,v in b["values"].items()}
            if any(v is None for v in vals.values()):raise ValueError("invalid expected value")
            b={"mode":"expectations","values":vals}
        else:raise ValueError("invalid baseline mode")
        entry={"id":sid,"source":src,"registry":reg,"baseline":b,"adapter_version":adapter.version}
        if src["adapter"] in ("git","git-manifest"):
            full=git_project_path(root,src["path"])
            if full!=src["path"]:entry["git_path"]=full
        configs.append(entry)
    c={**c,"sources":sorted(configs,key=lambda s:s["id"])}
    if len(canonical(c).encode())>MAX_CONFIG:raise ValueError("effective contract exceeds size limit")
    return root,c,hash_json(c)

def source_contract(c,h,e):
    return {"project":c["project"]+":"+e["id"],"registry":e["registry"]},hash_json({"project":h,"source":e})

def expected_origin(entry):
    src=entry["source"];kind=src["adapter"]
    return ("git:" if kind in ("git","git-manifest") else "file:")+entry.get("git_path",src["path"]) if "path" in src else kind+":"+src["package"]

def verified_batches(path,c,h):
    path=Path(path);rows=[];prev=ZERO
    if not path.exists():return rows
    if path.is_symlink() or path.stat().st_size>MAX_LEDGER:raise ValueError("invalid or oversized project ledger")
    byid={e["id"]:e for e in c["sources"]};seen_revisions=set();last_rev=None
    with path.open("rb") as f:
        while raw:=f.readline(MAX_BATCH+1):
            if len(raw)>MAX_BATCH:raise ValueError("batch byte cap")
            r=json.loads(raw,object_pairs_hook=_unique)
            keys={"schema","config_sha256","observed_at","revision","sources","prev","record_sha256"}
            strict_keys(r,keys,keys|{"manifests"})
            if r["schema"]!=BATCH or r["config_sha256"]!=h or r["prev"]!=prev:raise ValueError("batch chain/config mismatch")
            if r["record_sha256"]!=hash_json({k:v for k,v in r.items() if k!="record_sha256"}):raise ValueError("batch digest mismatch")
            stamp=datetime.fromisoformat(r["observed_at"])
            if stamp.utcoffset() is None or (rows and stamp<=datetime.fromisoformat(rows[-1]["observed_at"])):raise ValueError("batch timestamps not increasing")
            if not isinstance(r["sources"],dict) or set(r["sources"])!=set(byid):raise ValueError("batch source coverage mismatch")
            has_git=any(e["source"]["adapter"] in ("git","git-manifest") for e in byid.values())
            rev=r["revision"]
            if has_git and (not isinstance(rev,str) or not re.fullmatch(r"[0-9a-f]{40,64}",rev)) or not has_git and rev is not None:raise ValueError("invalid batch revision")
            if "manifests" in r:
                if not has_git:raise ValueError("manifest inventory requires a Git revision")
                valid_inventory(r["manifests"])
            if rev is not None:
                if rev!=last_rev and rev in seen_revisions:raise ValueError("Git revision revisited; use a new history for nonchronological comparisons")
                seen_revisions.add(rev);last_rev=rev
            for sid, value in r["sources"].items():
                e=byid[sid];src=e["source"];a=get_adapter(src)
                if value=={"status":"unavailable"}:continue
                if value=={"status":"absent"}:
                    if src["adapter"] not in ("git","git-manifest"):raise ValueError("only a Git tree can establish absence")
                    continue
                strict_keys(value,{"status","observation"})
                if value["status"]!="captured":raise ValueError("unknown source status")
                obs=value["observation"];p,sh=source_contract(c,h,e)
                if not isinstance(obs,dict) or not isinstance(obs.get("source_sha256"),str) or not HEX.fullmatch(obs["source_sha256"]):raise ValueError("invalid source evidence")
                if obs.get("source")!=expected_origin(e):raise ValueError("source origin mismatch")
                if src["adapter"] in ("git","git-manifest") and obs.get("source_revision")!=rev:raise ValueError("Git revision mismatch")
                if src["adapter"] in ("file","file-manifest","oci") and obs.get("source_revision")!=obs["source_sha256"]:raise ValueError("file revision mismatch")
                expected_kind={"git":"declared_version_configuration","git-manifest":"declared_version_configuration",
                "file":"declared_local_configuration","file-manifest":"declared_local_configuration","oci":"declared_oci_descriptor",
                "npm":"declared_package_metadata","pypi":"declared_package_metadata"}[src["adapter"]]
                if obs.get("evidence_kind")!=expected_kind:raise ValueError("evidence type mismatch")
                acq=datetime.fromisoformat(obs["observed_at"])
                if acq.utcoffset() is None or acq>stamp or (rows and acq<=datetime.fromisoformat(rows[-1]["observed_at"])):raise ValueError("invalid individual acquisition time")
                cap=Capture({},obs["source_sha256"],obs["source_revision"],obs["source"],obs["evidence_kind"])
                if obs!=capture_record(p,sh,a,cap,obs["fields"],stamp=obs["observed_at"]):raise ValueError("source contract/identity mismatch")
            prev=r["record_sha256"];rows.append(r)
            if len(rows)>MAX_RECORDS:raise ValueError("batch record cap")
    return rows

def _unique(items):
    result={}
    for k,v in items:
        if k in result:raise ValueError("duplicate JSON key")
        result[k]=v
    return result

def capture_multi(path,ledger,ref=None):
    root,c,h=load_multi(path);p=relative_path(root,ledger,exist=False);p.parent.mkdir(parents=True,exist_ok=True)
    lock=p.with_suffix(p.suffix+".lock");fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(fd);tmp=None
    try:
        rows=verified_batches(p,c,h)
        if len(rows)>=MAX_RECORDS:raise ValueError("batch record cap")
        any_git=any(e["source"]["adapter"] in ("git","git-manifest") for e in c["sources"])
        if ref is not None and not any_git:raise ValueError("ref requires Git source")
        rev=commit(root,ref or "HEAD") if any_git else None
        if rev is not None and rows and rows[-1]["revision"]!=rev:
            if any(r["revision"]==rev for r in rows):raise ValueError("Git revision revisited; use a new history for nonchronological comparisons")
            try:git(root,"merge-base","--is-ancestor",rows[-1]["revision"],rev)
            except ValueError as exc:raise ValueError("Git history must advance to a descendant; use a separate ledger for branch comparisons") from exc
        values={}
        for e in c["sources"]:
            src=e["source"];a=get_adapter(src);config,ch=source_contract(c,h,e)
            try:
                # A commit tree can prove that a file did not exist. That is a fact, not a gap.
                if src["adapter"] in ("git","git-manifest") and git_absent(root,rev,git_project_path(root,src["path"])):
                    values[e["id"]]={"status":"absent"};continue
                cap=a.capture(root,src,rev if src["adapter"] in ("git","git-manifest") else None)
                fields=project_fields(cap.document,e["registry"])
                obs=capture_record(config,ch,a,cap,fields)
            except (ValueError,OSError,TypeError,KeyError,RuntimeError):
                # No invented hashes, no raw source errors in the archive.
                values[e["id"]]={"status":"unavailable"};continue
            values[e["id"]]={"status":"captured","observation":obs}
        r={"schema":BATCH,"config_sha256":h,"observed_at":now(),"revision":rev,"sources":values,
           "prev":rows[-1]["record_sha256"] if rows else ZERO}
        if rev is not None:
            try:r["manifests"]=inventory(root,rev)
            except (ValueError,OSError):pass  # Left out: file changes outside the contract stay unknown.
        r["record_sha256"]=hash_json(r)
        if len(canonical(r).encode())+1>MAX_BATCH:raise ValueError("batch byte cap")
        with tempfile.NamedTemporaryFile(dir=p.parent,delete=False,mode="w",encoding="utf-8") as out:
            tmp=Path(out.name)
            for record in rows+[r]:out.write(canonical(record)+"\n")
        verified_batches(tmp,c,h);os.replace(tmp,p);tmp=None
        return r
    finally:
        if tmp is not None:tmp.unlink(missing_ok=True)
        lock.unlink(missing_ok=True)

def gap_flags(c,rows):
    cadence=c["frequency"]
    if cadence not in ("hourly","daily"):return [False]*len(rows)
    def bucket(row):
        dt=datetime.fromisoformat(row["observed_at"]).astimezone(timezone.utc)
        return dt.replace(minute=0,second=0,microsecond=0,hour=0 if cadence=="daily" else dt.hour)
    step=timedelta(days=1) if cadence=="daily" else timedelta(hours=1)
    return [False]+[bucket(b)-bucket(a)!=step for a,b in zip(rows,rows[1:])]

def file_changes(c,rows):
    """Files that exist in only one of the two endpoint revisions. Names, not effects."""
    first,last=rows[0],rows[-1];result={"added":[],"removed":[]};covered=set()
    for e in c["sources"]:
        if e["source"]["adapter"] not in ("git","git-manifest"):continue
        path=e["source"]["path"];covered.add(path)
        states=(first["sources"][e["id"]]["status"],last["sources"][e["id"]]["status"])
        if states==("absent","captured"):result["added"].append({"path":path,"source":e["id"]})
        if states==("captured","absent"):result["removed"].append({"path":path,"source":e["id"]})
    complete=all("manifests" in r and not r["manifests"]["omitted"] for r in (first,last))
    if all("manifests" in r for r in (first,last)):
        old,new=(set(r["manifests"]["paths"])-covered for r in (first,last))
        # A truncated or unrepresentable list cannot prove that a name was missing.
        if not first["manifests"]["omitted"]:result["added"]+=[{"path":p,"source":None} for p in new-old]
        if not last["manifests"]["omitted"]:result["removed"]+=[{"path":p,"source":None} for p in old-new]
    for rows_ in result.values():rows_.sort(key=lambda x:x["path"])
    return {**result,"inventory_complete":complete}

def report_multi(c,h,rows):
    if not rows:raise ValueError("capture project before reporting")
    flattened=[v["observation"] for r in rows for v in r["sources"].values() if v["status"]=="captured"]
    codes=replay(flattened);byobs=dict(zip((r["observation_id"] for r in flattened),codes))
    gaps=gap_flags(c,rows);sources=[]
    for e in c["sources"]:
        sid=e["id"];keys=sorted(field_key(f) for f in e["registry"]["fields"])
        captures=[r["sources"][sid].get("observation") for r in rows]
        fieldrows=[r["fields"] if r else {k:None for k in keys} for r in captures]
        # Fixed first batch baseline, even if a source failed; never backfill unseen baseline values.
        baseline=e["baseline"].get("values",fieldrows[0]);details=[];timeline=[]
        absent=[r["sources"][sid]["status"]=="absent" for r in rows];expected=e["baseline"]["mode"]=="expectations"
        for i,fields in enumerate(fieldrows):
            compared=[pair(baseline[k],fields.get(k)) for k in baseline]
            changed=compared.count("changed");known=changed+compared.count("unchanged")
            # No file on one side means no field to compare. Explicit expectations stay due.
            total=0 if not expected and (absent[0] or absent[i]) else len(baseline)
            timeline.append({"batch":i+1,"observed_at":rows[i]["observed_at"],"changed":changed,"known":known,"total":total,"absent":absent[i],
                             "distance":changed/known if known else None,"gap":gaps[i],"captured":captures[i] is not None})
        for k in keys:
            vals=[r.get(k) for r in fieldrows]
            base=baseline.get(k);comparison=pair(base,vals[-1]) if k in baseline else "not_in_baseline"
            if not expected:
                if absent[-1]:comparison="file_absent"
                elif absent[0]:comparison="not_in_baseline"
            history=[canonical(v) if v is not None else None for v in vals]
            distinct_revisions=None
            if e["source"]["adapter"] in ("git","git-manifest"):
                # Repeated reads of one immutable revision cannot inflate a drift window.
                revisions=[v["source_revision"] if v else None for v in captures]
                seen=set();unique=[]
                for revision,value in zip(revisions,history):
                    if revision is None or revision not in seen:unique.append(value)
                    if revision is not None:seen.add(revision)
                history=unique
                distinct_revisions=len({v for v in revisions if v is not None})
            pattern=classify_history(history) if not any(gaps) else "unknown"
            if distinct_revisions is not None and distinct_revisions<5 and pattern not in ("stable","unknown"):
                pattern="signal"
            details.append({"field":k,"baseline":base,"observed":vals[-1],"comparison":comparison,"window_pattern":pattern})
        current=timeline[-1]
        patterns={f["window_pattern"] for f in details if f["field"] in baseline}
        if not expected and not any(gaps) and absent[0]!=absent[-1] and (captures[-1] or captures[0]):
            status="added" if absent[0] and captures[-1] else "removed" if absent[-1] and captures[0] else "unknown"
        elif not expected and not any(gaps) and all(absent):status="not_present"
        elif not expected and not any(gaps) and any(absent) and all(a or r for a,r in zip(absent,captures)):status="instability"
        elif not current["known"] or current["known"]<current["total"] or any(gaps) or any(t["known"]<t["total"] or not t["captured"] for t in timeline):status="unknown"
        elif len(rows)==1 and (e["baseline"]["mode"]=="first_capture" or not current["changed"]):status="baseline"
        elif "structural_drift" in patterns or "progressive_drift" in patterns:status="persistent_drift"
        elif "instability" in patterns:status="instability"
        elif current["changed"] or "temporary" in patterns or "signal" in patterns:status="change_detected"
        else:status="unchanged"
        evidence=[{"batch":i+1,"lim_id":byobs[v["observation_id"]],"source_sha256":v["source_sha256"],"observed_at":v["observed_at"],
                   "source_revision":v["source_revision"],"observation_id":v["observation_id"],"record_sha256":rows[i]["record_sha256"]} for i,v in enumerate(captures) if v]
        sources.append({"id":sid,"status":status,"timeline":timeline,"fields":details,"captures":evidence})
    return {"schema":"lim-project-report-v2","project":c["project"],"frequency":c["frequency"],"config_sha256":h,"batches":len(rows),
            "axis":"git_revision_order" if all(e["source"]["adapter"] in ("git","git-manifest") for e in c["sources"]) else "capture_order","latest_at":rows[-1]["observed_at"],"latest_batch_sha256":rows[-1]["record_sha256"],"sources":sources,
            "file_changes":file_changes(c,rows),
            "classification_scope":"Known selected declared/observed fields only. Distance = changed / comparable baseline fields, not semantic distance or runtime proof."}

def write_atomic(path,data):
    if path.is_symlink():raise ValueError("output may not be a symlink")
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False,mode="w",encoding="utf-8") as f:
        f.write(data);tmp=Path(f.name)
    try:os.replace(tmp,path)
    finally:tmp.unlink(missing_ok=True)

def generate_multi(path,ledger,out,goals=None):
    root,c,h=load_multi(path);rows=verified_batches(relative_path(root,ledger,exist=False),c,h);result=report_multi(c,h,rows)
    if goals is not None:
        from project_alignment import load_goals,evaluate_alignment
        contract,goal_sha=load_goals(root,goals)
        result["alignment"]=evaluate_alignment(c,h,rows,result,contract,goal_sha)
    dest=relative_path(root,out,exist=False);dest.mkdir(parents=True,exist_ok=True)
    from project_signal import report_markdown,signal_svg,badge_svg
    write_atomic(dest/"report.json",json.dumps(result,indent=2,ensure_ascii=False,sort_keys=True)+"\n")
    write_atomic(dest/"report.md",report_markdown(result))
    write_atomic(dest/"signal.svg",signal_svg(result))
    write_atomic(dest/"badge.svg",badge_svg(result))
    return result

def release_multi(path,ledger,out,current,previous=None,goals=None):
    root,c,h=load_multi(path)
    if c["frequency"]!="release":raise ValueError("release comparison requires release frequency")
    if goals is not None:
        from project_alignment import load_goals
        load_goals(root,goals)
    if relative_path(root,ledger,exist=False).exists():raise ValueError("release needs a fresh ledger; remove "+str(ledger)+" or choose another path with --ledger")
    current=release_commit(root,current)
    if previous is None:previous,_=prior_tag(root,current)
    else:previous=release_commit(root,previous)
    if previous==current:raise ValueError("previous and current must differ")
    if previous:
        git(root,"merge-base","--is-ancestor",previous,current);capture_multi(path,ledger,previous)
    capture_multi(path,ledger,current)
    return generate_multi(path,ledger,out,goals)

def draft_config(root,mode="git"):
    root=Path(root).resolve()
    entries=detected(root,mode)
    if not entries:raise ValueError("no supported manifest filenames found")
    if len(entries)>MAX_SOURCES:raise ValueError("too many candidates; select a bounded subset")
    proposed={"schema":SCHEMA,"project":re.sub(r"[^A-Za-z0-9_.-]+","-",root.name).strip("-.")[:63] or "project","frequency":"release" if mode=="git" else "manual","sources":entries}
    name(proposed["project"])
    # The proposal is deliberately not named lim.yaml and cannot run until saved under the reviewed name.
    path=root/"lim.proposed.json"
    with path.open("x",encoding="utf-8") as f:json.dump(proposed,f,indent=2,sort_keys=True);f.write("\n")
    return path

def approve_config(root):
    """Explicit human approval of the reviewed draft, with private paths ignored."""
    root=Path(root).resolve()
    proposal=root/"lim.proposed.json"
    if proposal.is_symlink():raise ValueError("refusing symlink proposal")
    _,reviewed,_=load_multi(proposal)  # validates source contracts without fetching or reading them
    reviewed={**reviewed,"sources":[{k:v for k,v in entry.items() if k not in ("adapter_version","git_path")} for entry in reviewed["sources"]]}
    dest=root/"lim.yaml";ignore=root/".gitignore"
    if dest.exists() or dest.is_symlink():raise ValueError("lim.yaml already exists")
    if ignore.is_symlink():raise ValueError("refusing symlink .gitignore")
    prior=ignore.read_text() if ignore.exists() else ""
    if len(prior)>64000:raise ValueError("oversized .gitignore")
    # Write ignore rules first so even an interrupted approval cannot expose .lim.
    missing=[x for x in (".lim/","lim.proposed.json") if x not in prior.splitlines()]
    if missing:
        with ignore.open("a",encoding="utf-8") as f:f.write(("\n" if prior and not prior.endswith("\n") else "")+"\n".join(missing)+"\n")
    with dest.open("x",encoding="utf-8") as f:json.dump(reviewed,f,indent=2,sort_keys=True);f.write("\n")
    return dest
