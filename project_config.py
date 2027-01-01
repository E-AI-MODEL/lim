"""Strict, declarative LIM project configuration and reviewed field mappings."""
import hashlib
import json
import math
from pathlib import Path
import re
from lim_vector import canonical

MAX_CONFIG=128_000
MAX_SOURCE=2_000_000
NAME=re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:/@+-]{0,127}\Z")
SECRET=re.compile(r"(?:^|[_.-])(password|passwd|secret|token|apikey|api_key|credential|private_key|authorization)(?:$|[_.-])",re.I)
# A key such as "pbkdf2-password" is a package name when its value can only be a
# version range. Any other value under a credential-shaped key withholds the map.
_ATOM=r"(?:[~^<>=]{1,2}\s?v?\d{1,9}(?:\.(?:\d{1,9}|x|\*)){0,2}|v?\d{1,9}\.\d{1,9}\.(?:\d{1,9}|x|\*)|\d{1,9}\.(?:x|\*))(?:-(?:alpha|beta|rc|next|canary)(?:\.?\d{1,9}){0,3})?"
VERSION_RANGE=re.compile(r"(?:\*|latest|next|workspace:[*^~]|"+_ATOM+r"(?:(?: \|\| | - | )"+_ATOM+r"){0,7})\Z")
TYPES={"string","integer","number","boolean","string_set","string_map","digest"}
DIGEST=re.compile(r"sha256:[0-9a-f]{64}\Z")

def hash_json(obj):return hashlib.sha256(canonical(obj).encode()).hexdigest()

def bounded_read(path,limit=MAX_SOURCE):
    with open(path,"rb") as f:raw=f.read(limit+1)
    if len(raw)>limit:raise ValueError("input size limit exceeded")
    return raw

def relative_path(root,value,*,exist=True):
    if not isinstance(value,str) or not value or len(value)>512:raise ValueError("invalid path")
    candidate=Path(value)
    if candidate.is_absolute() or any(x in (".","..") for x in candidate.parts) or "\\" in value:raise ValueError("use a confined relative path")
    p=(root/candidate).resolve(strict=exist)
    if not p.is_relative_to(root.resolve()):raise ValueError("path escapes project")
    return p

def pairs(items):
    result={}
    for k,v in items:
        if not isinstance(k,str) or k in result:raise ValueError("duplicate or non-string key")
        result[k]=v
    return result

def parse(raw,*,yaml_allowed=False,yaml12=False):
    if len(raw)>MAX_SOURCE:raise ValueError("document too large")
    text=raw.decode("utf-8")
    try:
        return json.loads(text,object_pairs_hook=pairs,parse_constant=lambda _:(_ for _ in ()).throw(ValueError("nonfinite JSON")))
    except json.JSONDecodeError:
        if not yaml_allowed:raise
    # YAML support is independent of every core LLM-free API. Safe loader only;
    # reject aliases, anchors, explicit tags and duplicate keys before construction.
    try:import yaml
    except ImportError as e:raise ValueError("YAML requires pip install '.[config]' (JSON is also valid configuration)") from e
    try:
        for tok in yaml.scan(text,Loader=yaml.SafeLoader):
            if isinstance(tok,(yaml.tokens.AliasToken,yaml.tokens.AnchorToken,yaml.tokens.TagToken)):raise ValueError("YAML aliases, anchors and explicit tags are not supported")
    except yaml.YAMLError as e:raise ValueError("invalid YAML syntax") from e
    class Loader(yaml.SafeLoader):pass
    def mapping(loader,node):
        return pairs([(loader.construct_object(k,deep=True),loader.construct_object(v,deep=True)) for k,v in node.value])
    Loader.add_constructor("tag:yaml.org,2002:map",mapping)
    # Strict timestamps remain strings; no YAML-specific Python date types.
    Loader.yaml_implicit_resolvers={k:[(t,r) for t,r in rows if t!="tag:yaml.org,2002:timestamp" and (not yaml12 or t!="tag:yaml.org,2002:bool")] for k,rows in yaml.SafeLoader.yaml_implicit_resolvers.items()}
    if yaml12:Loader.add_implicit_resolver("tag:yaml.org,2002:bool",re.compile(r"^(?:true|True|TRUE|false|False|FALSE)$"),list("tTfF"))
    try:return yaml.load(text,Loader=Loader)
    except yaml.YAMLError as e:raise ValueError("invalid YAML syntax") from e

def strict_keys(obj,required,allowed=None):
    if not isinstance(obj,dict) or not required<=set(obj) or set(obj)-(allowed or required):raise ValueError("incomplete or unexpected configuration keys")

def name(value):
    if not isinstance(value,str) or not NAME.fullmatch(value) or SECRET.search(value):raise ValueError("invalid or sensitive identifier")
    return value

def clean_str(value):
    return isinstance(value,str) and 0<len(value)<=300 and value.isprintable() and not any(c in value for c in "\r\n") and not re.search(r"https?://[^/\s]+@|-----BEGIN .*PRIVATE KEY-----|\b(?:ghp_|github_pat_|sk-)[A-Za-z0-9_-]{12,}",value)

def typed(value,typ):
    if value is None:return None
    if typ=="string":return value if clean_str(value) else None
    if typ=="digest":return value if isinstance(value,str) and DIGEST.fullmatch(value) else None
    if typ=="boolean":return value if type(value) is bool else None
    if typ=="integer":return value if type(value) is int and abs(value)<10**18 else None
    if typ=="number":
        if type(value) not in (int,float) or not math.isfinite(value) or abs(value)>=10**18:return None
        return int(value) if type(value) is float and value.is_integer() else value
    if typ=="string_set":
        return sorted(set(value)) if isinstance(value,list) and len(value)<=100 and all(clean_str(v) for v in value) else None
    if typ=="string_map":
        return dict(sorted(value.items())) if isinstance(value,dict) and len(value)<=100 and all(clean_str(k) and clean_str(v) and (not SECRET.search(k) or VERSION_RANGE.match(v)) for k,v in value.items()) else None
    raise ValueError("unapproved field type")

def registry(obj):
    strict_keys(obj,{"schema","version","adapter","fields"})
    if obj["schema"]!="lim-field-registry-v1":raise ValueError("unknown field registry")
    name(obj["version"]);name(obj["adapter"])
    if not isinstance(obj["fields"],list) or not 1<=len(obj["fields"])<=64:raise ValueError("field limit")
    ids=set();paths=set()
    for f in obj["fields"]:
        strict_keys(f,{"id","path","type","layer"},{"id","path","type","layer","aliases"})
        fid=name(f["id"]);p=f["path"]
        if not isinstance(p,list) or not 1<=len(p)<=8 or any(not isinstance(x,str) or not x or len(x)>128 or SECRET.search(x) or not x.isprintable() for x in p):raise ValueError("invalid/sensitive field path")
        if fid in ids or tuple(p) in paths or f["type"] not in TYPES or f["layer"] not in ("declared","observed","reported"):raise ValueError("ambiguous or invalid field mapping")
        ids.add(fid);paths.add(tuple(p))
        if "aliases" in f:
            if f["type"]!="string" or not isinstance(f["aliases"],dict) or len(f["aliases"])>30 or not all(clean_str(k) and clean_str(v) for k,v in f["aliases"].items()):raise ValueError("invalid explicit aliases")
    return obj

def field_key(f):return f["layer"]+"/"+f["id"]

def project_fields(doc,reg):
    result={}
    for f in reg["fields"]:
        v=doc
        for key in f["path"]:
            if not isinstance(v,dict) or key not in v:v=None;break
            v=v[key]
        v=typed(v,f["type"])
        if isinstance(v,str) and f.get("aliases"):v=f["aliases"].get(v,v)
        result[field_key(f)]=v
    return result

def load_config(path):
    path=Path(path).resolve();root=path.parent
    c=parse(bounded_read(path,MAX_CONFIG),yaml_allowed=True)
    strict_keys(c,{"schema","project","source","registry","frequency","baseline"})
    if c["schema"]!="lim-project-v1":raise ValueError("unknown project schema")
    name(c["project"])
    if c["frequency"] not in ("manual","release","hourly","daily"):raise ValueError("invalid capture frequency")
    if not isinstance(c["source"],dict) or "adapter" not in c["source"]:raise ValueError("source adapter required")
    r=c["registry"]
    if isinstance(r,str):r=parse(bounded_read(relative_path(root,r),MAX_CONFIG),yaml_allowed=True)
    r=registry(r)
    if r["adapter"]!=c["source"]["adapter"]:raise ValueError("registry not scoped to selected adapter")
    b=c["baseline"]
    if not isinstance(b,dict) or b.get("mode") not in ("first_capture","expectations"):raise ValueError("invalid baseline")
    if b["mode"]=="first_capture":strict_keys(b,{"mode"})
    else:
        strict_keys(b,{"mode","values"});fs={field_key(f):f for f in r["fields"]}
        if not isinstance(b["values"],dict) or not b["values"] or set(b["values"])-set(fs):raise ValueError("invalid expected fields")
        for k,v in b["values"].items():
            normalized=typed(v,fs[k]["type"])
            if normalized is None:raise ValueError("invalid expected value")
            b["values"][k]=normalized
    c={**c,"registry":r}
    return root,c,hash_json(c)
