"""Evidence-scoped project report: known changes, unknowns, and baselines."""
from longitudinal import classify_history
from project_store import replay
from project_config import field_key,typed,canonical
from datetime import datetime,timezone,timedelta

def pair(old,new):
    if old is None or new is None:return "unknown"
    return "unchanged" if type(old)==type(new) and old==new else "changed"

def make_report(config,config_sha,rows,*,codes=None):
    if not rows:raise ValueError("capture the project before reporting")
    if codes is None:codes=replay(rows)
    first,last=rows[0],rows[-1]
    types={field_key(f):f["type"] for f in config["registry"]["fields"]}
    if any(set(r["fields"])!=set(types) or any(v is not None and typed(v,types[k])!=v for k,v in r["fields"].items()) for r in rows):raise ValueError("ledger fields do not match registry")
    cadence=config["frequency"];gaps=0
    if cadence in ("hourly","daily"):
        def period(x):
            dt=datetime.fromisoformat(x["observed_at"]).astimezone(timezone.utc)
            return dt.replace(minute=0,second=0,microsecond=0,hour=0 if cadence=="daily" else dt.hour)
        step=timedelta(days=1) if cadence=="daily" else timedelta(hours=1)
        gaps=sum(period(b)-period(a)!=step for a,b in zip(rows,rows[1:]))
    expected=config["baseline"].get("values",first["fields"])
    keys=sorted(last["fields"]);summary={"changed":0,"unchanged":0,"unknown":0,"not_in_baseline":0,"baseline_established":0}
    details=[]
    for k in keys:
        v=last["fields"][k];base=expected.get(k)
        vs="not_in_baseline" if k not in expected else pair(base,v)
        if len(rows)==1 and config["baseline"]["mode"]=="first_capture":vs="baseline_established" if v is not None else "unknown"
        last_pair=pair(rows[-2]["fields"].get(k),v) if len(rows)>1 else "unknown"
        summary[vs]+=1
        # Classifier refers to the observed sequence only; version captures and
        # published metadata can never establish actual runtime drift.
        vals=[r["fields"].get(k) for r in rows]
        state=classify_history([canonical(v) if v is not None else None for v in vals]) if len(rows)>=2 and not gaps else "unknown"
        if len(rows)<5 and state not in ("stable","unknown"):state="signal"
        details.append({"field":k,"baseline":base,"observed":v,"baseline_comparison":vs,
                        "previous_comparison":last_pair,"window_pattern":state,"known_observations":sum(x is not None for x in vals)})
    capture_refs=[{"observation_id":r["observation_id"],"lim_id":c,"observed_at":r["observed_at"],
                   "source_sha256":r["source_sha256"],"source_revision":r["source_revision"],"record_sha256":r["record_sha256"]} for r,c in zip(rows,codes)]
    return {"schema":"lim-project-report-v1","project":config["project"],"frequency":config["frequency"],"config_sha256":config_sha,
            "source":last["source"],"evidence_kind":last["evidence_kind"],"baseline_mode":config["baseline"]["mode"],
            "observations":len(rows),"cadence_gap_pairs":gaps,"summary":summary,"fields":details,"captures":capture_refs,
            "classification_scope":"Captured comparable projected values only; not a runtime proof, compliance certification, causal inference or prediction. Two observations only signal change."}

def markdown(report):
    import json,html
    def cell(v):
        text=html.escape(json.dumps(v,ensure_ascii=False,sort_keys=True),quote=False)
        for mark in ("|","[","]","(",")","!","`","*","_"):
            text=text.replace(mark,f"&#{ord(mark)};")
        return text.replace("\n"," ")
    r=report
    out=[f'# LIM observation report: {r["project"]}',"",f'Observed captures: **{r["observations"]}**. Evidence: `{r["evidence_kind"]}`. Cadence gaps: {r["cadence_gap_pairs"]}.',f'Baseline: `{r["baseline_mode"]}`. Source: `{r["source"]}`.',"",
         " | ".join(f"{k}: **{v}**" for k,v in r["summary"].items()),"",
         "| Field | Baseline | Current | Comparison | Previous | Window pattern |","|---|---|---|---|---|---|"]
    for row in r["fields"]:
        out.append("| "+" | ".join(cell(row[k]) for k in ("field","baseline","observed","baseline_comparison","previous_comparison","window_pattern"))+" |")
    out+=["","## Evidence",f'Configuration SHA-256: `{r["config_sha256"]}`',"","| Observation (UTC) | Source revision | Source SHA-256 |","|---|---|---|"]
    for c in r["captures"]:out.append("| "+" | ".join(cell(c[k]) for k in ("observed_at","source_revision","source_sha256"))+" |")
    out+=["","Complete measurement identifiers and record digests are in the matching JSON report.","",r["classification_scope"],""]
    return "\n".join(out)
