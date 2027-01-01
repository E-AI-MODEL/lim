"""LIM's LLM-free, bounded, append-only observation pipeline.

Public source authorization is a reviewed registry, not a discovery crawl.
Only adapter-projected structured metadata leaves the collector.
"""
import argparse
from datetime import datetime,timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import tempfile
import time
import urllib.parse
import urllib.request
from lim_vector import canonical,VectorStore
from semantic_adapter import project
from semantic_registry import valid,CONTRACTS,CONCEPTS
from public_panel import PANEL_HOSTS,validate_source,validate_fields,panel_collect,bucket,panel_report

VERSION="lim-ingest-v1"
MAX_HTTP=100
MAX_BYTES=2_000_000
MAX_SHARD_RECORDS=250
MAX_ARCHIVE_RECORDS=250_000
MAX_ARCHIVE_BYTES=250_000_000
ROLE=re.compile(r"[a-z][a-z0-9-]{0,80}\Z")
WORKER_VERSION=re.compile(r"\d+\.\d+\.\d+(?:-[a-zA-Z0-9.-]+)?\Z")
SAFE_ID=re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:/@+\-]{0,255}\Z")
SHA256=re.compile(r"[0-9a-f]{64}\Z")
SHA1=re.compile(r"[0-9a-f]{40}\Z")
REPO=re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+\Z")
TAG=re.compile(r"v\d+\.\d+\.\d+\Z")
PACKAGE=re.compile(r"(?:@[a-z0-9_.-]+/)?[a-z0-9_.-]+\Z")
STABLE_VERSION=re.compile(r"\d+\.\d+\.\d+\Z")
VERSION_RANGE=re.compile(r"[A-Za-z0-9.*^~<>=|+ -]{1,120}\Z")


def utc():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def sha(raw):return hashlib.sha256(raw).hexdigest()


def git_blob(raw):return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()


def safe_id(value):
    return isinstance(value,str) and bool(SAFE_ID.fullmatch(value))


def input_registry(path):
    data=json.loads(Path(path).read_text())
    if data["version"]!="lim-source-registry-v1":raise ValueError("unrecognized registry")
    sources={}
    for s in data["sources"]:
        sid=s["id"];repo=s["repo"]
        if not safe_id(sid) or sid in sources or not REPO.fullmatch(repo):raise ValueError("invalid source")
        if s["kind"]=="npm_package_releases":
            if s["contract"]!="npm-package-metadata-v1" or not PACKAGE.fullmatch(s["package"]) or s["repo"]!="npm/"+s["package"] or not 1<=s["version_limit"]<=200:raise ValueError("invalid npm package source")
        elif s["kind"]=="public_snapshot":
            validate_source(s)
        elif s["kind"]=="local_semantic":
            if s["contract"] not in CONTRACTS or s.get("public_nonpersonal") is not True:raise ValueError("unapproved local source")
        elif s["kind"]=="github_action_releases":
            if s["contract"]!="github-action-metadata-v1" or not 1<=s["tag_limit"]<=24 or not 1<=s.get("tag_pages",1)<=2:raise ValueError("invalid action source")
        elif s["kind"]=="github_factory_receipts":
            if repo!="E-AI-MODEL/EAIwork-" or s["contract"]!="eaiwork-factory-receipt-v1" or s["branch"]!="autonomy/workers" or s["path"]!="generated/receipts" or not 1<=s["receipt_limit"]<=48:raise ValueError("invalid factory source")
        else:raise ValueError("unreviewed adapter")
        sources[sid]=s
    if sum(s.get("tag_limit",s.get("receipt_limit",0))+s.get("tag_pages",1) for s in sources.values() if s["kind"]!="local_semantic")+1>MAX_HTTP:
        raise ValueError("source registry exceeds per-run request bound")
    return sources


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None


class PublicGitHub:
    """GET only, HTTPS exact hosts, bounded bytes and request count; no retry on stops."""
    def __init__(self,*,max_requests=MAX_HTTP,delay=.10):
        self.open=urllib.request.build_opener(NoRedirect())
        self.count=0;self.limit=max_requests;self.delay=delay
    def fetch(self,url):
        parsed=urllib.parse.urlsplit(url)
        if parsed.scheme!="https" or parsed.netloc not in ("api.github.com","raw.githubusercontent.com","registry.npmjs.org",*PANEL_HOSTS) or parsed.username or parsed.password:
            raise ValueError("only approved HTTPS transport")
        if self.count>=self.limit:raise ValueError("request cap reached")
        self.count+=1
        if self.count>1:time.sleep(self.delay)
        headers={"User-Agent":"EAI-LIM-public-observation/1.0 (https://github.com/E-AI-MODEL/lim)","Accept":"application/vnd.github+json" if parsed.netloc=="api.github.com" else ("application/vnd.npm.install-v1+json" if parsed.netloc=="registry.npmjs.org" else ("application/json" if parsed.netloc in PANEL_HOSTS else "text/plain"))}
        # Existing workflow token only on GitHub API; never to raw content hosts.
        if parsed.netloc=="api.github.com" and os.environ.get("GH_TOKEN"):
            headers["Authorization"]="Bearer "+os.environ["GH_TOKEN"]
        with self.open.open(urllib.request.Request(url,headers=headers),timeout=15) as result:
            if result.status!=200:raise ValueError("non-200")
            body=result.read(MAX_BYTES+1)
            if len(body)>MAX_BYTES:raise ValueError("response size cap exceeded")
            return body
    def api(self,path):
        return json.loads(self.fetch("https://api.github.com/"+path.lstrip("/")))
    def raw(self,repo,rev,path):
        if not REPO.fullmatch(repo) or not SHA1.fullmatch(rev) or not safe_id(path) or ".." in path.split("/"):
            raise ValueError("raw locator rejected")
        return self.fetch("https://raw.githubusercontent.com/"+repo+"/"+rev+"/"+urllib.parse.quote(path,safe="/"))

    def npm(self,package):
        if not PACKAGE.fullmatch(package):raise ValueError("unapproved package locator")
        return self.fetch("https://registry.npmjs.org/"+urllib.parse.quote(package,safe=""))


def action_projection(raw):
    # Strictly parse runs.using, runs.main and the reviewed legacy runs.plugin.
    # A full YAML parser is unnecessary for this narrow published format. Reject
    # duplicate, quoted/multiline/expanded or non-simple values rather than guessing.
    lines=raw.decode("utf-8").splitlines()
    runs=[i for i,l in enumerate(lines) if l.strip()=="runs:" and l==l.lstrip()]
    if len(runs)!=1:raise ValueError("unsupported action metadata runs declaration")
    use={}
    for line in lines[runs[0]+1:]:
        if not line.strip() or line.lstrip().startswith("#"):continue
        if line==line.lstrip():break
        match=re.fullmatch(r"  (using|main|plugin):\s*([A-Za-z0-9_./-]+)\s*",line)
        if match:
            key,value=match.groups()
            if key in use:raise ValueError("duplicate action field")
            use[key]=value
        elif re.match(r"  (using|main|plugin):",line):
            # simple single/double quoted scalar allowed, no YAML escapes or tags
            match=re.fullmatch(r"""  (using|main|plugin):\s*(['"])([A-Za-z0-9_./-]+)\2\s*""",line)
            if not match or match[1] in use:raise ValueError("unsupported scalar")
            use[match[1]]=match[3]
    if "plugin" in use:
        # Historical first-party checkout and upload actions declared runner plugins.
        # This is not a file entrypoint and must never be treated as node runtime.
        if set(use)!={"plugin"} or use["plugin"] not in ("publish","checkout","checkoutV1_1"):raise ValueError("unsupported legacy plugin declaration")
        return {"declared/runtime/action":"runner-plugin","declared/entrypoint/action":None}
    if "using" not in use:raise ValueError("runtime not observed")
    if use["using"] not in ("node12","node16","node20","node24","docker","composite"):
        raise ValueError("unsupported runtime")
    return project("github-action-metadata-v1",{"runs":use})["fields"]

def npm_projection(metadata):
    """Allowlisted registry facts only (no publisher names, scripts, URLs, or text)."""
    fields={}
    engines=metadata.get("engines")
    node=(engines or {}).get("node") if isinstance(engines,dict) else None
    fields["declared/node_engine_range"]=node if isinstance(node,str) and VERSION_RANGE.fullmatch(node) else None
    # Distinguish an absent dependency object (unknown) from an explicitly empty one.
    for source,key in [("dependencies","declared/dependencies"),("peerDependencies","declared/peer_dependencies"),("optionalDependencies","declared/optional_dependencies")]:
        values=metadata.get(source)
        if isinstance(values,dict) and len(values)<=128 and all(PACKAGE.fullmatch(k) and isinstance(v,str) and VERSION_RANGE.fullmatch(v) for k,v in values.items()):
            fields[key]=sorted([[k,v] for k,v in values.items()])
        else:fields[key]=None
    # These are publisher-provided registry flags, not proof of actual install behavior.
    flag=metadata.get("hasInstallScript");fields["declared/install_script_flag"]=flag if type(flag) is bool else None
    return fields


def receipt_projection(r):
    # The published execution receipt is a claimed record of invocation, not proof.
    fields={}
    for k,out in [("taskKind","observed/task_kind"),("worker","observed/worker_identity"),
                  ("version","observed/worker_version"),("origin","observed/worker_origin"),("result","observed/receipt_result")]:
        value=r.get(k)
        allowed=(isinstance(value,str) and
                 ((k in ("taskKind","worker") and ROLE.fullmatch(value)) or
                  (k=="version" and WORKER_VERSION.fullmatch(value)) or
                  (k=="origin" and value in ("signed-package","built-in","builtin","local")) or
                  (k=="result" and value in ("accepted","refused","failed","completed","skipped"))))
        fields[out]=value if allowed else None
    for k,out in [("sourceSha256","observed/worker_source_sha256"),("contractSha256","observed/worker_contract_sha256")]:
        val=r.get(k);fields[out]=val if isinstance(val,str) and SHA256.fullmatch(val) else None
    a=r.get("attestation")
    fields["observed/attestation_digest"]=a.split(":",1)[1] if isinstance(a,str) and a.startswith("certificate:") and SHA256.fullmatch(a[12:]) else None
    return fields


def source_scope(source,locator):
    return source["repo"]+":"+locator if source["kind"]=="public_snapshot" else source["repo"]

def record(source,*,revision,locator,document_key,raw_sha,fields,observed_at,source_time=None,source_version=None):
    out={"schema":VERSION,"source_id":source["id"],"scope":source_scope(source,locator),
         "method":VERSION+":"+source["contract"],"evidence_kind":source["evidence_kind"],
         "revision":revision,"locator":locator,"document_key":document_key,
         "source_sha256":raw_sha,"observed_at":observed_at,"source_time":source_time,
         "source_version":source_version,"fields":fields}
    # Immutable document identity: source, document, item. Repeated fetch time is not a new identity.
    out["id"]=sha(canonical([out["source_id"],document_key,locator]).encode())
    out["record_sha256"]=sha(canonical(out).encode())
    validate_record(out,{source["id"]:source})
    return out


def validate_record(r,sources):
    if not isinstance(r,dict) or set(r)!={"schema","source_id","scope","method","evidence_kind","revision","locator","document_key","source_sha256","observed_at","source_time","source_version","fields","id","record_sha256"}:
        raise ValueError("invalid record schema")
    if r["schema"]!=VERSION or r["source_id"] not in sources:raise ValueError("unregistered source")
    source=sources[r["source_id"]]
    if (r["scope"],r["method"],r["evidence_kind"])!=(source_scope(source,r["locator"]),VERSION+":"+source["contract"],source["evidence_kind"]):raise ValueError("source contract mismatch")
    if not all(safe_id(r[x]) for x in ["locator","document_key"]):raise ValueError("bad provenance locator")
    if not SHA1.fullmatch(r["revision"]) or not SHA256.fullmatch(r["source_sha256"]):raise ValueError("invalid source digest")
    if not isinstance(r["observed_at"],str):raise ValueError("missing observation time")
    for x in ["observed_at","source_time"]:
        if r[x] is not None and datetime.fromisoformat(r[x]).utcoffset() is None:raise ValueError("timezone required")
    if r["source_version"] is not None and not safe_id(r["source_version"]):raise ValueError("invalid source version")
    fields=r["fields"]
    if source["kind"]=="github_action_releases":
        if set(fields)!={"declared/runtime/action","declared/entrypoint/action"}:raise ValueError("unapproved action field")
        if fields["declared/runtime/action"] not in ("node12","node16","node20","node24","docker","composite","runner-plugin"):raise ValueError("invalid runtime")
        entry=fields["declared/entrypoint/action"]
        if fields["declared/runtime/action"]=="runner-plugin" and entry is not None:raise ValueError("plugin is not a file entrypoint")
        if entry is not None and (not safe_id(entry) or ".." in entry.split("/")):raise ValueError("invalid entrypoint")
    elif source["kind"]=="github_factory_receipts":
        if set(fields)!=set(receipt_projection({})):raise ValueError("unapproved receipt field")
        if any(v is not None and (not isinstance(v,str) or not safe_id(v)) for v in fields.values()):raise ValueError("invalid receipt field")
        for label,key in [("taskKind","observed/task_kind"),("worker","observed/worker_identity"),("version","observed/worker_version"),("origin","observed/worker_origin"),("result","observed/receipt_result")]:
            if fields[key]!=receipt_projection({label:fields[key]})[key]:raise ValueError("unapproved receipt categorical value")
        for key in ("observed/worker_source_sha256","observed/worker_contract_sha256","observed/attestation_digest"):
            if fields[key] is not None and not SHA256.fullmatch(fields[key]):raise ValueError("invalid receipt digest")
    elif source["kind"]=="npm_package_releases":
        if set(fields)!=set(npm_projection({})):raise ValueError("unapproved package field")
        meta={"engines":{"node":fields["declared/node_engine_range"]},"hasInstallScript":fields["declared/install_script_flag"]}
        for k,f in [("dependencies","declared/dependencies"),("peerDependencies","declared/peer_dependencies"),("optionalDependencies","declared/optional_dependencies")]:
            value=fields[f]
            if value is not None:
                if not isinstance(value,list) or any(not isinstance(x,list) or len(x)!=2 or not all(isinstance(y,str) for y in x) for x in value):raise ValueError("unapproved dependency field")
                meta[k]=dict(value)
        if canonical(npm_projection(meta))!=canonical(fields):raise ValueError("invalid npm field values")
    elif source["kind"]=="public_snapshot":
        validate_source(source);validate_fields(source,r["locator"],fields)
        if r["document_key"]!="snapshot:"+bucket(source,r["observed_at"])+":"+r["locator"] or r["revision"]!=r["source_sha256"][:40] or r["source_version"] is not None:
            raise ValueError("invalid panel provenance")
    elif source["kind"]=="local_semantic":
        allowed=set(CONTRACTS[source["contract"]].values())
        if not fields:raise ValueError("empty semantic projection")
        for key,value in fields.items():
            pieces=key.split("/",2)
            if len(pieces)!=3 or pieces[1] not in allowed or not safe_id(pieces[2]):raise ValueError("unapproved semantic field")
            layer,kind,_=CONCEPTS[pieces[1]]
            if pieces[0]!=layer or (value is not None and not valid(kind,value)):raise ValueError("semantic type mismatch")
    elif source["kind"]=="synthetic-test":
        if set(fields)!={"declared/runtime/action","declared/entrypoint/action"}:raise ValueError("invalid test field")
        if not all(safe_id(v) for v in fields.values()):raise ValueError("invalid test value")
    else:raise ValueError("unsupported adapter")
    expected=sha(canonical([r["source_id"],r["document_key"],r["locator"]]).encode())
    content={k:v for k,v in r.items() if k!="record_sha256"}
    if r["id"]!=expected or r["record_sha256"]!=sha(canonical(content).encode()):raise ValueError("record integrity failure")


def collect(sources,seen_documents,client):
    records=[];outcomes=[]
    for sid,s in sorted(sources.items()):
        accepted=skipped=failed=0
        errors={}
        def stop_reason(exc):
            name=type(exc).__name__
            if hasattr(exc,"code"):name+=":"+str(exc.code)
            errors[name]=errors.get(name,0)+1
            return getattr(exc,"code",None) in (401,403,429) or (not isinstance(exc,ValueError) and sum(errors.values())>=2)
        try:
            if s["kind"]=="public_snapshot":
                batch,skipped=panel_collect(s,seen_documents,client,record,sha,utc)
                records.extend(batch);accepted+=len(batch)
            elif s["kind"]=="github_action_releases":
                attempted=0;stop=False
                for page in range(1,s.get("tag_pages",1)+1):
                    if stop or attempted>=s["tag_limit"]:break
                    tags=client.api(f'repos/{s["repo"]}/tags?per_page=100&page={page}')
                    for tag in tags:
                        if attempted>=s["tag_limit"]:break
                        name=tag.get("name","");rev=tag.get("commit",{}).get("sha","")
                        if not TAG.fullmatch(name) or not SHA1.fullmatch(rev):skipped+=1;continue
                        doc=f'{name}:{rev}:action.yml'
                        if (sid,doc) in seen_documents:skipped+=1;continue
                        attempted+=1
                        try:
                            raw=client.raw(s["repo"],rev,"action.yml")
                            fields=action_projection(raw)
                            records.append(record(s,revision=rev,locator="action.yml",document_key=doc,
                                                  raw_sha=sha(raw),fields=fields,observed_at=utc(),source_version=name))
                            accepted+=1
                        except Exception as exc:
                            failed+=1
                            if stop_reason(exc):stop=True;break
                    if len(tags)<100:break
            elif s["kind"]=="npm_package_releases":
                raw=client.npm(s["package"]);payload=json.loads(raw)
                if payload.get("name")!=s["package"] or not isinstance(payload.get("versions"),dict):
                    raise ValueError("invalid package registry document")
                versions=sorted((v for v in payload["versions"] if STABLE_VERSION.fullmatch(v)),
                                key=lambda v:tuple(map(int,v.split("."))),reverse=True)
                for v in versions:
                    if accepted>=s["version_limit"]:break
                    meta=payload["versions"][v];dist=meta.get("dist") or {}
                    rev=dist.get("shasum","")
                    if meta.get("name")!=s["package"] or meta.get("version")!=v or not isinstance(rev,str) or not SHA1.fullmatch(rev):
                        skipped+=1;continue
                    fields=npm_projection(meta)
                    doc=f'{v}:{rev}:{sha(canonical(fields).encode())[:16]}'
                    if (sid,doc) in seen_documents:skipped+=1;continue
                    records.append(record(s,revision=rev,locator=f'{s["package"]}@{v}',document_key=doc,
                                          raw_sha=sha(raw),fields=fields,observed_at=utc(),source_version=v))
                    accepted+=1
            elif s["kind"]=="github_factory_receipts":
                ref=client.api(f'repos/{s["repo"]}/branches/'+urllib.parse.quote(s["branch"],safe="/"))
                rev=ref["commit"]["sha"]
                listing=client.api(f'repos/{s["repo"]}/contents/{s["path"]}?ref={rev}')
                candidates=sorted((x for x in listing if re.fullmatch(r"\d{6}-\d+-\d+\.json",x.get("name","")) and SHA1.fullmatch(x.get("sha","")) and x.get("type")=="file"),key=lambda x:x["name"],reverse=True)
                attempted=0
                for x in candidates:
                    if attempted>=s["receipt_limit"]:break
                    name=x["name"];doc=f'{name}:{x["sha"]}'
                    if (sid,doc) in seen_documents:skipped+=1;continue
                    attempted+=1
                    try:
                        raw=client.raw(s["repo"],rev,s["path"]+"/"+name)
                        if git_blob(raw)!=x["sha"]:raise ValueError("source blob mismatch")
                        payload=json.loads(raw)
                        if payload.get("format")!="eaiwork-factory-receipts-v1" or not isinstance(payload.get("receipts"),list) or len(payload["receipts"])>100:
                            raise ValueError("unsupported receipt schema")
                        batch=[]
                        for i,r in enumerate(payload["receipts"]):
                            fields=receipt_projection(r)
                            if fields["observed/worker_identity"] is None:continue
                            batch.append(record(s,revision=rev,locator=f'{s["path"]}/{name}/receipt/{i}',document_key=doc,raw_sha=sha(raw),fields=fields,
                                                observed_at=utc(),source_time=payload.get("at")))
                        records.extend(batch);accepted+=len(batch)
                        if not batch:skipped+=1
                    except Exception as exc:
                        failed+=1
                        if stop_reason(exc):break
        except Exception as exc:failed+=1;stop_reason(exc)
        outcomes.append({"source_id":sid,"new_records":accepted,"skipped_documents":skipped,"failed_documents":failed,"failure_types":errors})
    return records,outcomes


class Archive:
    """Immutable JSONL shards, hash-chained manifest. Single writer; Git publishes the tree atomically."""
    def __init__(self,root,sources):
        self.root=Path(root);self.root.mkdir(parents=True,exist_ok=True)
        self.sources=sources;self.manifest=self.root/"manifest.jsonl"
        self.shards=self.root/"shards";self.shards.mkdir(exist_ok=True)
    def entries(self):
        if not self.manifest.exists():
            if any(self.shards.iterdir()):raise ValueError("orphaned shards")
            return []
        rows=[];prev="0"*64
        for line in self.manifest.read_text().splitlines():
            item=json.loads(line)
            if set(item)!={"path","sha256","count","prev","entry_sha256"}:raise ValueError("manifest schema")
            if item["prev"]!=prev or sha(canonical({k:v for k,v in item.items() if k!="entry_sha256"}).encode())!=item["entry_sha256"]:
                raise ValueError("manifest chain invalid")
            if not re.fullmatch(r"shards/\d{6}-[0-9a-f]{16}\.jsonl",item["path"]):raise ValueError("invalid shard path")
            if not 1<=item["count"]<=MAX_SHARD_RECORDS:raise ValueError("shard count")
            if not item["path"].startswith(f"shards/{len(rows)+1:06}-"):raise ValueError("shard ordinal")
            prev=item["entry_sha256"];rows.append(item)
        if {p.name for p in self.shards.iterdir()}!={Path(i["path"]).name for i in rows}:raise ValueError("orphaned or missing shards")
        return rows
    def records(self):
        for e in self.entries():
            path=self.root/e["path"];raw=path.read_bytes()
            if sha(raw)!=e["sha256"]:raise ValueError("shard digest mismatch")
            lines=raw.splitlines()
            if len(lines)!=e["count"]:raise ValueError("shard count mismatch")
            for line in lines:
                r=json.loads(line);validate_record(r,self.sources);yield r
    def _seen(self,cache):
        con=sqlite3.connect(cache);con.execute("CREATE TABLE IF NOT EXISTS seen(id TEXT PRIMARY KEY,identity TEXT,source TEXT,document TEXT)")
        con.execute("DELETE FROM seen")
        for r in self.records():
            identity=sha(canonical([r["source_sha256"],r["fields"]]).encode())
            try:con.execute("INSERT INTO seen VALUES(?,?,?,?)",(r["id"],identity,r["source_id"],r["document_key"]))
            except sqlite3.IntegrityError:raise ValueError("duplicate archive record")
        con.commit();return con
    def documents(self):
        with tempfile.TemporaryDirectory(dir=self.root) as td:
            con=self._seen(Path(td)/"seen.db")
            docs=set(con.execute("SELECT DISTINCT source,document FROM seen"));con.close();return docs
    def append(self,records):
        entries=self.entries();added=duplicate=0;batch=[];new_entries=[]
        existing_count=sum(e["count"] for e in entries)
        existing_bytes=sum((self.root/e["path"]).stat().st_size for e in entries)
        staged_bytes=0
        with tempfile.TemporaryDirectory(dir=self.root) as td:
            con=self._seen(Path(td)/"seen.db")
            def flush():
                nonlocal staged_bytes
                if not batch:return
                raw="".join(canonical(r)+"\n" for r in batch).encode();hashval=sha(raw)
                staged_bytes+=len(raw)
                if existing_bytes+staged_bytes>MAX_ARCHIVE_BYTES:raise ValueError("archive byte budget reached; separate reviewed storage required")
                seq=len(entries)+len(new_entries)+1
                path=f"shards/{seq:06}-{hashval[:16]}.jsonl"
                previous=(new_entries or entries)[-1]["entry_sha256"] if new_entries or entries else "0"*64
                item={"path":path,"sha256":hashval,"count":len(batch),"prev":previous}
                item["entry_sha256"]=sha(canonical(item).encode())
                # Stage in temp directory so validation failures never change archive.
                (Path(td)/Path(path).name).write_bytes(raw)
                new_entries.append(item);batch.clear()
            for r in records:
                validate_record(r,self.sources)
                identity=sha(canonical([r["source_sha256"],r["fields"]]).encode())
                old=con.execute("SELECT identity FROM seen WHERE id=?",(r["id"],)).fetchone()
                if old:
                    if old[0]!=identity:raise ValueError("identity conflict")
                    duplicate+=1;continue
                con.execute("INSERT INTO seen VALUES(?,?,?,?)",(r["id"],identity,r["source_id"],r["document_key"]))
                batch.append(r);added+=1
                if existing_count+added>MAX_ARCHIVE_RECORDS:raise ValueError("archive record budget reached; separate reviewed storage required")
                if len(batch)>=MAX_SHARD_RECORDS:flush()
            flush();con.close()
            # Atomic file moves in single-writer local checkout; a Git commit is the publication boundary.
            for e in new_entries:
                name=Path(e["path"]).name;os.replace(Path(td)/name,self.root/e["path"])
            if new_entries:
                temp=self.root/"manifest.tmp"
                temp.write_text("".join(canonical(e)+"\n" for e in entries+new_entries))
                os.replace(temp,self.manifest)
        return {"added":added,"duplicates":duplicate,"new_shards":len(new_entries)}
    def rebuild(self,path):
        destination=Path(path)
        if destination.exists():raise ValueError("index destination already exists")
        destination.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=destination.parent) as td:
            work=Path(td)/"index.tmp"
            store=VectorStore(work);count=0
            try:
                # The verified archive is durable; the new index can be recreated
                # after an interruption. Only expose it after an integrity check.
                store.db.execute("PRAGMA journal_mode=MEMORY")
                store.db.execute("PRAGMA synchronous=OFF")
                for r in self.records():
                    store.add_projection(scope=r["scope"],method=r["method"],
                        observation_id=r["id"],observed_at=r["observed_at"],fields=r["fields"],source_sha=r["source_sha256"])
                    count+=1
                if store.db.execute("SELECT COUNT(*) FROM observation").fetchone()[0]!=count:raise ValueError("index count mismatch")
                if store.db.execute("PRAGMA integrity_check").fetchone()[0]!="ok":raise ValueError("index integrity check failed")
            finally:store.close()
            os.replace(work,destination)
        return count


def local_records(source,lines):
    if source.get("kind")!="local_semantic" or source.get("public_nonpersonal") is not True:
        raise ValueError("local source not approved")
    for line in lines:
        if len(line)>MAX_BYTES:raise ValueError("local record over size cap")
        envelope=json.loads(line)
        if set(envelope)-{"revision","locator","source_version","source_time","entity","payload"}:
            raise ValueError("unexpected envelope field")
        payload=envelope["payload"]
        # The raw supplied payload is never retained. User/operator must establish
        # rights, source identity and absence of personal or confidential content.
        normalized=project(source["contract"],payload,envelope.get("entity"))
        checksum=sha(canonical(payload).encode())
        doc=f'{envelope["revision"]}:{envelope["locator"]}'
        yield record(source,revision=envelope["revision"],locator=envelope["locator"],document_key=doc,
                     raw_sha=checksum,fields=normalized["fields"],observed_at=utc(),
                     source_time=envelope.get("source_time"),source_version=envelope.get("source_version"))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--registry",default=str(Path(__file__).with_name("sources.json") if Path(__file__).with_name("sources.json").exists() else Path(__file__).parent / "eai_lim" / "sources.json"));p.add_argument("--archive",required=True)
    p.add_argument("command",choices=["collect","verify","rebuild","ingest-jsonl","panel-report"]);p.add_argument("--db");p.add_argument("--source")
    args=p.parse_args();sources=input_registry(args.registry);archive=Archive(args.archive,sources)
    if args.command=="collect":
        if args.source and args.source not in sources:p.error("unknown --source")
        selected={args.source:sources[args.source]} if args.source else sources
        client=PublicGitHub();records,outcomes=collect(selected,archive.documents(),client)
        print(json.dumps({"requests":client.count,"sources":outcomes,**archive.append(records)},indent=2,sort_keys=True))
    elif args.command=="ingest-jsonl":
        import sys
        if args.source not in sources:p.error("--source must be an approved local source")
        print(json.dumps(archive.append(local_records(sources[args.source],sys.stdin)),sort_keys=True))
    elif args.command=="panel-report": print(json.dumps(panel_report(archive.records()),indent=2,sort_keys=True))
    elif args.command=="verify": print(json.dumps({"verified_records":sum(1 for _ in archive.records()),"shards":len(archive.entries())}))
    else:
        if not args.db:p.error("--db required")
        if Path(args.db).exists():p.error("rebuild into a new database path")
        print(json.dumps({"indexed_records":archive.rebuild(args.db)}))

if __name__=="__main__":main()
