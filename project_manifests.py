"""Reviewed manifest projections: no code, shell, build, imports or remote discovery."""
import re
import tomllib
from pathlib import Path
from project_config import parse, strict_keys, bounded_read, relative_path, MAX_SOURCE
from project_adapters import Capture, digest, repo_path, git, commit, git_project_path

# The fields are deliberately small: declared configuration, not runtime proof.
FIELDS = {
    "npm": (("node-runtime", "string"), ("dependencies", "string_map"), ("dev-dependencies", "string_map"), ("package-version", "string")),
    "python": (("requires-python", "string"), ("dependencies", "string_set"), ("build-requires", "string_set"), ("package-version", "string")),
    "rust": (("edition", "string"), ("rust-version", "string"), ("dependency-names", "string_set"), ("package-version", "string")),
    "go": (("module", "string"), ("go-version", "string"), ("toolchain", "string"), ("require-count", "integer")),
    "docker": (("base-images", "string_set"), ("stage-count", "integer"), ("final-user", "string")),
    "workflow": (("events", "string_set"), ("job-ids", "string_set"), ("runner-labels", "string_set"), ("action-refs", "string_set")),
}
FILENAMES = {"package.json":"npm", "pyproject.toml":"python", "Cargo.toml":"rust", "go.mod":"go", "Dockerfile":"docker"}

WORKFLOWS=".github/workflows/"
MAX_INVENTORY=200

def manifest_name(path):
    """Is this project-relative path one of the filenames that detection knows?"""
    if path in FILENAMES:return True
    rest=path[len(WORKFLOWS):] if path.startswith(WORKFLOWS) else ""
    return bool(rest) and "/" not in rest and Path(rest).suffix in (".yml",".yaml")

def inventory(root,rev):
    """Known manifest filenames in one commit. Names only, contents are not read."""
    prefix=git(root,"rev-parse","--show-prefix").decode("utf-8").rstrip("\n")
    raw=git(root,"ls-tree","-z","--full-tree",rev,"--",*[prefix+p for p in FILENAMES],prefix+WORKFLOWS)
    paths=[];omitted=0
    for entry in raw.split(b"\0"):
        if not entry:continue
        meta,_,path=entry.partition(b"\t")
        path=path.decode("utf-8","replace")[len(prefix):]
        known=manifest_name(path)
        # Regular files only, as in detection. A link or directory in this place proves nothing.
        if not meta.startswith(b"100"):
            omitted+=known;continue
        if not known:continue
        try:paths.append(repo_path(path))
        except ValueError:omitted+=1
    for folder in (".github",".github/workflows"):
        entry=git(root,"ls-tree","-z","--full-tree",rev,"--",prefix+folder)
        if entry and not entry.startswith(b"040000 tree "):omitted+=1;break
    paths.sort();omitted+=len(paths[MAX_INVENTORY:])
    return {"paths":paths[:MAX_INVENTORY],"omitted":omitted}

def valid_inventory(value):
    strict_keys(value,{"paths","omitted"});paths=value["paths"]
    if type(value["omitted"]) is not int or value["omitted"]<0 or not isinstance(paths,list) or len(paths)>MAX_INVENTORY:raise ValueError("invalid manifest inventory")
    if any(not isinstance(p,str) or not manifest_name(repo_path(p)) for p in paths) or paths!=sorted(set(paths)):raise ValueError("invalid manifest inventory")

def profile(fmt, adapter):
    return {"schema":"lim-field-registry-v1", "version":"manifest-"+fmt+"-v1", "adapter":adapter,
            "fields":[{"id":k,"path":[k],"type":typ,"layer":"declared"} for k,typ in FIELDS[fmt]]}

def obj(value):
    return value if isinstance(value,dict) else {}

def strings(value):
    return value if isinstance(value,list) and all(isinstance(x,str) for x in value) else None

def go_projection(text):
    result={k:None for k,_ in FIELDS["go"]}
    count=0; block=None
    for raw in text.splitlines():
        # go.mod comments are //; a line with an unexpected quote is unknown.
        line=raw.split("//",1)[0].strip()
        if not line:continue
        if block:
            if line==")":block=None;continue
            if block=="require":
                if not re.fullmatch(r"[A-Za-z0-9._~+/-]+\s+v[0-9][A-Za-z0-9.+-]*",line):raise ValueError("unrecognized require syntax")
                count+=1
            continue
        parts=line.split()
        if parts[0] in ("module","go","toolchain"):
            if len(parts)!=2 or not re.fullmatch(r"[A-Za-z0-9._~+/-]+",parts[1]):raise ValueError("unexpected Go directive")
            key={"module":"module","go":"go-version","toolchain":"toolchain"}[parts[0]]
            if result[key] is not None:raise ValueError("duplicate Go directive")
            result[key]=parts[1]
        elif parts[0] in ("require","replace","exclude","retract","tool","ignore"):
            if parts[1:]==["("]:block=parts[0]
            elif parts[0]=="require":
                if not re.fullmatch(r"require\s+[A-Za-z0-9._~+/-]+\s+v[0-9][A-Za-z0-9.+-]*",line):raise ValueError("unrecognized require syntax")
                count+=1
        else:raise ValueError("unexpected Go directive")
    if block or not result["module"]:raise ValueError("incomplete Go manifest")
    result["require-count"]=count
    return result

def docker_projection(text):
    # Only simple, single-line FROM and USER statements; fail closed for heredoc,
    # nonstandard escape and continued directives rather than guessing.
    bases=[]; stages=0; user=None
    for raw in text.splitlines():
        line=raw.strip()
        if not line:continue
        if line.startswith("#"):
            if re.match(r"#\s*escape\s*=",line,re.I):raise ValueError("unsupported Docker escape directive")
            continue
        if "<<" in line or line.endswith("\\"):raise ValueError("complex Docker syntax not projected")
        parts=line.split()
        if parts[0].upper()=="FROM":
            tokens=parts[1:]
            if tokens and tokens[0].startswith("--platform="):tokens=tokens[1:]
            if not tokens or (len(tokens)!=1 and not (len(tokens)==3 and tokens[1].upper()=="AS")):raise ValueError("unexpected Docker FROM")
            if not re.fullmatch(r"[A-Za-z0-9_./:@-]+",tokens[0]):raise ValueError("nonliteral base image")
            stages+=1;bases.append(tokens[0]);user=None
        elif parts[0].upper()=="USER" and stages:
            user=parts[1] if len(parts)==2 and re.fullmatch(r"[A-Za-z0-9_.:-]+",parts[1]) else None
    if not stages:raise ValueError("no FROM directive")
    return {"base-images":sorted(set(bases)),"stage-count":stages,"final-user":user}

def workflow_projection(doc):
    doc=obj(doc);ev=doc.get("on");jobs=doc.get("jobs")
    events=sorted(ev) if isinstance(ev,dict) else ([ev] if isinstance(ev,str) else strings(ev))
    if not isinstance(jobs,dict):return {"events":events,"job-ids":None,"runner-labels":None,"action-refs":None}
    refs=[];labels=[];refs_known=True;labels_known=True
    for job in jobs.values():
        if not isinstance(job,dict):raise ValueError("invalid workflow job")
        ru=job.get("runs-on")
        if isinstance(ru,str):labels.append(ru)
        elif strings(ru) is not None:labels+=ru
        else:labels_known=False
        if "uses" in job:
            if isinstance(job["uses"],str):refs.append(job["uses"])
            else:refs_known=False
        steps=job.get("steps",[])
        if not isinstance(steps,list):refs_known=False;continue
        for step in steps:
            if not isinstance(step,dict):refs_known=False;continue
            if "uses" in step:
                if isinstance(step["uses"],str):refs.append(step["uses"])
                else:refs_known=False
    return {"events":events,"job-ids":sorted(jobs),"runner-labels":sorted(set(labels)) if labels_known else None,
            "action-refs":sorted(set(refs)) if refs_known else None}

def project_manifest(raw,fmt):
    if fmt=="go":return go_projection(raw.decode("utf-8"))
    if fmt=="docker":return docker_projection(raw.decode("utf-8"))
    if fmt in ("python","rust"):doc=tomllib.loads(raw.decode("utf-8"))
    else:doc=parse(raw,yaml_allowed=fmt=="workflow",yaml12=fmt=="workflow")
    if not isinstance(doc,dict):raise ValueError("manifest is not an object")
    if fmt=="npm":return {"node-runtime":obj(doc.get("engines")).get("node"),"dependencies":doc.get("dependencies"),
                          "dev-dependencies":doc.get("devDependencies"),"package-version":doc.get("version")}
    if fmt=="python":
        data=obj(doc.get("project"));return {"requires-python":data.get("requires-python"),"dependencies":data.get("dependencies"),
          "build-requires":obj(doc.get("build-system")).get("requires"),"package-version":data.get("version")}
    if fmt=="rust":
        data=obj(doc.get("package")); deps=doc.get("dependencies")
        return {"edition":data.get("edition"),"rust-version":data.get("rust-version"),"dependency-names":sorted(deps) if isinstance(deps,dict) else None,"package-version":data.get("version")}
    if fmt=="workflow":return workflow_projection(doc)
    raise ValueError("unapproved manifest type")

class ManifestAdapter:
    def __init__(self,mode):
        self.mode=mode;self.version=mode+"-manifest-v1"
    def validate(self,source):
        strict_keys(source,{"adapter","path","format"});p=repo_path(source["path"])
        fmt=source["format"]
        if fmt not in FIELDS or (FILENAMES.get(Path(p).name)!=fmt and not (fmt=="workflow" and p.startswith(".github/workflows/") and p.endswith((".yml",".yaml")))):
            raise ValueError("path does not match approved manifest type")
    def capture(self,root,source,ref=None):
        self.validate(source);path=source["path"]
        if self.mode=="git":
            revision=commit(root,ref or "HEAD");path=git_project_path(root,path)
            info=git(root,"ls-tree","--full-tree",revision,"--",path).decode("utf-8").split("\t",1)[0].split()
            if len(info)!=3 or info[0] not in ("100644","100755") or info[1]!="blob":raise ValueError("manifest is not a regular Git blob")
            oid=info[2]
            if int(git(root,"cat-file","-s",oid))>MAX_SOURCE:raise ValueError("manifest too large")
            raw=git(root,"cat-file","blob",oid);kind="declared_version_configuration"
        else:
            if ref is not None:raise ValueError("local manifest cannot use git ref")
            raw=bounded_read(relative_path(root,path));revision=digest(raw);kind="declared_local_configuration"
        return Capture(project_manifest(raw,source["format"]),digest(raw),revision,self.mode+":"+path,kind)

def detected(root,mode="git",skipped=None):
    """Read known filenames only. Does not read file contents or activate sources."""
    root=Path(root).resolve(); candidates=[]
    paths=[(root/p,fmt) for p,fmt in FILENAMES.items()]
    workflow=root/".github"/"workflows"
    if (root/".github").is_symlink() or workflow.is_symlink():workflow=None
    if workflow is not None and workflow.is_dir():
        paths.extend((p,"workflow") for p in sorted(workflow.iterdir()) if p.suffix in (".yaml",".yml"))
    for path,fmt in paths:
        if path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(root):
            p=path.relative_to(root).as_posix()
            try:repo_path(p)
            except ValueError:
                # One unusual filename must not block the other sources.
                if skipped is not None:skipped.append(p)
                continue
            ident=fmt if fmt!="workflow" else "workflow-"+re.sub(r"[^A-Za-z0-9_.-]","-",path.stem)[:40]
            if any(x["id"]==ident for x in candidates):ident=ident[:50]+"-"+digest(p.encode())[:10]
            adapter=mode+"-manifest";src={"adapter":adapter,"path":p,"format":fmt}
            ManifestAdapter(mode).validate(src)
            candidates.append({"id":ident,"source":src,"registry":profile(fmt,adapter)})
    return sorted(candidates,key=lambda x:x["id"])
