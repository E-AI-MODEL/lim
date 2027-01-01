"""Static adapter SDK and built-in local / explicitly selected public sources."""
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile
from typing import Protocol
import urllib.parse
import urllib.request
from project_config import (MAX_SOURCE, bounded_read, relative_path, parse, strict_keys,
                            DIGEST, name, clean_str)

@dataclass(frozen=True)
class Capture:
    document:dict
    source_sha256:str
    revision:str
    origin:str
    evidence_kind:str

class Adapter(Protocol):
    version:str
    def validate(self,source:dict):...
    def capture(self,root:Path,source:dict,ref:str|None=None)->Capture:...

def digest(raw):return hashlib.sha256(raw).hexdigest()

def evidence(raw,revision,origin,kind,*,yaml_allowed=False,document=None):
    doc=parse(raw,yaml_allowed=yaml_allowed) if document is None else document
    if not isinstance(doc,dict):raise ValueError("source document must be an object")
    return Capture(doc,digest(raw),revision,origin,kind)

def structured_path(value):
    value=repo_path(value)
    if Path(value).suffix.lower() not in (".json",".yaml",".yml"):raise ValueError("use a JSON/YAML structured document")
    return value

def repo_path(value):
    if not isinstance(value,str) or not re.fullmatch(r"[A-Za-z0-9_.@/ -]{1,300}",value) or value.startswith(("-","/")) or any(p in ("",".","..") or p!=p.strip() for p in value.split("/")):
        raise ValueError("invalid relative Git object path")
    if any(p.lower() in (".git","secrets","credentials","id_rsa","id_ed25519") or p.lower().startswith(".env") or p.lower().endswith((".pem",".key")) for p in value.split("/")):raise ValueError("refusing sensitive path")
    return value

def git(root,*args):
    # No shell, no interpolation, no hooks, no checkout of source code.
    with tempfile.TemporaryFile() as out:
        p=subprocess.Popen(["git","-C",str(root),*args],stdout=out,stderr=subprocess.DEVNULL)
        try:p.wait(timeout=12)
        except subprocess.TimeoutExpired:p.kill();p.wait();raise ValueError("Git read timed out")
        if p.returncode!=0:raise ValueError("Git source/ref not available")
        if out.tell()>MAX_SOURCE:raise ValueError("Git object too large")
        out.seek(0);return out.read()

def git_project_path(root,path):
    """Config-relative path mapped to exact repository-root blob path."""
    prefix=git(root,"rev-parse","--show-prefix").decode("utf-8").rstrip("\n")
    return repo_path(prefix+repo_path(path))

def git_absent(root,rev,full):
    """True only if the commit's tree proves the path does not exist.

    An unreadable tree raises. A path below a symlink or submodule is not proof.
    """
    parts=repo_path(full).split("/")
    for i in range(1,len(parts)+1):
        entry=git(root,"ls-tree","-z","--full-tree",rev,"--","/".join(parts[:i]))
        if not entry:return True
        if i<len(parts) and not entry.startswith(b"040000 tree "):return False
    return False

REF=re.compile(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,255}\Z")
def commit(root,ref):
    if not isinstance(ref,str) or not REF.fullmatch(ref) or ".." in ref or "//" in ref:raise ValueError("invalid Git ref")
    rev=git(root,"rev-parse","--verify","--end-of-options",ref+"^{commit}").decode().strip()
    if not re.fullmatch(r"[0-9a-f]{40,64}",rev):raise ValueError("invalid resolved commit")
    return rev

def release_commit(root,ref):
    try:return commit(root,ref)
    except ValueError as exc:
        if str(exc)!="Git source/ref not available":raise
        shallow=git(root,"rev-parse","--is-shallow-repository").decode().strip()=="true"
        hint="this is a shallow clone, run: git fetch --unshallow --tags" if shallow else "check the name with: git tag --list"
        raise ValueError("Git ref not found: "+ref+"; "+hint) from exc

def prior_tag(root,current):
    """Nearest reachable version tag before current commit; no GitHub release assumption."""
    if git(root,"rev-parse","--is-shallow-repository").decode().strip()=="true":raise ValueError("release comparison requires full Git history and tags")
    try:
        p=git(root,"rev-parse","--verify","--end-of-options",current+"^").decode().strip()
        tag=git(root,"describe","--tags","--abbrev=0","--match","v[0-9]*",p).decode().strip()
    except ValueError:return None,None
    return commit(root,tag),tag

class FileAdapter:
    version="file-structured-v1"
    def validate(self,source):strict_keys(source,{"adapter","path"});structured_path(source["path"])
    def capture(self,root,source,ref=None):
        self.validate(source)
        if ref is not None:raise ValueError("ref applies only to Git or explicit package version")
        p=relative_path(root,source["path"])
        raw=bounded_read(p)
        return evidence(raw,digest(raw),"file:"+source["path"],"declared_local_configuration",yaml_allowed=p.suffix.lower()!=".json")

class GitAdapter:
    version="git-structured-v1"
    def validate(self,source):strict_keys(source,{"adapter","path"});structured_path(source["path"])
    def capture(self,root,source,ref=None):
        self.validate(source);rev=commit(root,ref or "HEAD")
        # Size checked before reading the blob. Commit and path are validated.
        full=git_project_path(root,source["path"]);locator=rev+":"+full
        if int(git(root,"cat-file","-s",locator))>MAX_SOURCE:raise ValueError("Git object too large")
        raw=git(root,"show",locator)
        return evidence(raw,rev,"git:"+full,"declared_version_configuration",yaml_allowed=Path(source["path"]).suffix.lower()!=".json")

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def fetch(url,host):
    parsed=urllib.parse.urlsplit(url)
    if parsed.scheme!="https" or parsed.netloc!=host or parsed.username or parsed.password:raise ValueError("unapproved public source")
    req=urllib.request.Request(url,headers={"User-Agent":"EAI-LIM-project/0.2 (https://github.com/E-AI-MODEL/lim)","Accept":"application/json"})
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=12) as res:
        if res.status!=200:raise ValueError("source request failed")
        raw=res.read(MAX_SOURCE+1)
        if len(raw)>MAX_SOURCE:raise ValueError("public response too large")
        return raw

PKG=re.compile(r"(?:@[a-z0-9_.-]+/)?[a-z0-9_.-]+\Z")
PYPI=re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}\Z")
VER=re.compile(r"[A-Za-z0-9][A-Za-z0-9_.+-]{0,89}\Z")
class PackageAdapter:
    def __init__(self,kind):self.kind=kind;self.version=kind+"-metadata-v1"
    def validate(self,source):
        strict_keys(source,{"adapter","package","version"})
        pattern=PKG if self.kind=="npm" else PYPI
        if not isinstance(source["package"],str) or not pattern.fullmatch(source["package"]) or not isinstance(source["version"],str) or not VER.fullmatch(source["version"]):raise ValueError("explicit package/version required")
    def capture(self,root,source,ref=None):
        self.validate(source)
        if ref is not None:raise ValueError("package version is pinned in project config")
        pkg=source["package"];v=source["version"];p=urllib.parse.quote(pkg,safe="");vs=urllib.parse.quote(v,safe="")
        if self.kind=="npm":
            raw=fetch("https://registry.npmjs.org/"+p+"/"+vs,"registry.npmjs.org");doc=parse(raw)
            actual=doc.get("version")
            if doc.get("name")!=pkg or not isinstance(actual,str) or not VER.fullmatch(actual) or (v!="latest" and actual!=v):raise ValueError("package identity mismatch")
            v=actual
            # Only factual fields; no authors, scripts, readme, URLs or advisory payloads.
            from ingestion import npm_projection
            fields=npm_projection(doc)
            data={"name":pkg,"version":v,"node_engine":fields["declared/node_engine_range"],"dependencies":dict(fields["declared/dependencies"]) if fields["declared/dependencies"] is not None else None,"install_script":fields["declared/install_script_flag"]}
        else:
            raw=fetch("https://pypi.org/pypi/"+p+("/json" if v=="latest" else "/"+vs+"/json"),"pypi.org");doc=parse(raw);info=doc.get("info",{})
            norm=lambda x:re.sub(r"[-_.]+","-",x).lower()
            actual=info.get("version")
            if not isinstance(info.get("name"),str) or norm(info["name"])!=norm(pkg) or not isinstance(actual,str) or not VER.fullmatch(actual) or (v!="latest" and actual!=v):raise ValueError("package identity mismatch")
            v=actual
            # Only registry facts; distribution digest values, no file downloads.
            files=doc.get("urls")
            digests=sorted({x.get("digests",{}).get("sha256") for x in files if isinstance(x,dict) and isinstance(x.get("digests",{}).get("sha256"),str) and re.fullmatch(r"[0-9a-f]{64}",x["digests"]["sha256"])}) if isinstance(files,list) else None
            data={"name":pkg,"version":v,"requires_python":info.get("requires_python"),"file_count":len(files) if isinstance(files,list) else None,"distribution_sha256":digests}
        return evidence(raw,v,self.kind+":"+pkg,"declared_package_metadata",document=data)

class OCIAdapter(FileAdapter):
    version="oci-descriptor-v1"
    def capture(self,root,source,ref=None):
        c=super().capture(root,source,ref)
        d=c.document
        if not isinstance(d.get("digest"),str) or not DIGEST.fullmatch(d["digest"]) or type(d.get("size")) is not int or d["size"]<0 or not clean_str(d.get("mediaType")):
            raise ValueError("expected an exported OCI content descriptor")
        # Digest is a declared descriptor identifier. We do not download/execute the image.
        fields={k:d[k] for k in ("digest","size","mediaType")}
        return Capture(fields,c.source_sha256,c.revision,c.origin,"declared_oci_descriptor")

ADAPTERS={"file":FileAdapter(),"git":GitAdapter(),"npm":PackageAdapter("npm"),"pypi":PackageAdapter("pypi"),"oci":OCIAdapter()}

def get_adapter(source):
    kind=source.get("adapter")
    if kind in ("git-manifest","file-manifest"):
        from project_manifests import ManifestAdapter
        a=ManifestAdapter(kind.split("-")[0])
    else:a=ADAPTERS.get(kind)
    if a is None:raise ValueError("unregistered adapter; no arbitrary host or executable adapters")
    a.validate(source);return a
