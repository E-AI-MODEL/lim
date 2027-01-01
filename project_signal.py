"""Readable, non-alarmist, self-contained view of verified baseline comparisons."""
from html import escape
from datetime import datetime,timezone,timedelta
import json

# These are observations, not severity levels. Amber denotes insufficient evidence only.
COLORS={"baseline":"#60758b","unchanged":"#60758b","change_detected":"#2573a9",
        "persistent_drift":"#2573a9","instability":"#536ba7","unknown":"#986320",
        "added":"#2573a9","removed":"#2573a9","not_present":"#60758b"}
LABELS={"baseline":"Baseline only","unchanged":"No change","change_detected":"Change observed",
        "persistent_drift":"Retained change","instability":"Variable history","unknown":"Incomplete data",
        "added":"File added","removed":"File removed","not_present":"File not in these versions"}
INK="#162d42"; MUTED="#4f6477"; GRID="#d6e0e9"; BLUE="#2573a9"; BG="#ffffff"

def esc(v):return escape(str(v),quote=True)

def pct(v):return "—" if v is None else f"{100*v:.0f}%"

def public_state(report,as_of=None):
    """Mark overdue cadence at generation; the asset is a timestamped snapshot."""
    stamp=datetime.fromisoformat(report["latest_at"])
    now=as_of or datetime.now(timezone.utc)
    cadence=report["frequency"]
    overdue=cadence in ("hourly","daily") and now-stamp>timedelta(hours=1 if cadence=="hourly" else 24)
    return overdue,now.isoformat(timespec="seconds")

def aggregate_at(sources,i):
    points=[s["timeline"][i] for s in sources]
    changed=sum(x["changed"] for x in points);known=sum(x["known"] for x in points);total=sum(x["total"] for x in points)
    return changed,known,total,any(x["gap"] or not (x["captured"] or x.get("absent")) for x in points)

def changed_fields(report):
    """Structured changes for private reports; callers must opt into public value disclosure."""
    out=[]
    for source in report["sources"]:
        for row in source.get("fields",[]):
            if row["comparison"]=="changed":
                out.append({"source":source["id"],"field":row["field"],"baseline":row["baseline"],
                            "observed":row["observed"],"pattern":row["window_pattern"]})
    return out

def file_counts(report):
    """Reports written before file changes existed have no such entry."""
    changes=report.get("file_changes") or {}
    return len(changes.get("added",[])),len(changes.get("removed",[]))

def files_text(report):
    counts=dict(zip(("added","removed"),file_counts(report)))
    return " · ".join(f"{n} file{'s' if n!=1 else ''} {k}" for k,n in counts.items() if n)

def unestablished(report):
    """Fields without a comparison although the file exists, so readers can see what is missing."""
    out=[]
    for source in report["sources"]:
        for row in source.get("fields",[]):
            if row["comparison"]!="unknown":continue
            sides=[label for label,value in (("baseline",row["baseline"]),("latest",row["observed"])) if value is None]
            out.append((source["id"]+"/"+row["field"]," and ".join(sides)))
    return out

def _cell(value):
    text=json.dumps(value,ensure_ascii=False,sort_keys=True)
    if len(text)>240:text=text[:237]+"…"
    # Private report still treats arbitrary selected field values as untrusted display text.
    return escape(text,quote=False).replace("|","&#124;").replace("**","&#42;&#42;").replace("`","&#96;").replace("[","&#91;").replace("]","&#93;").replace("\n"," ")

def report_markdown(report):
    out=[f'# LIM: {esc(report["project"])}',"",f'Latest batch: `{report["latest_at"]}` · {report["batches"]} batches.',"",
        "![LIM configuration changes; see counts and selected fields below](signal.svg)","",
        "Changes are differences from a reviewed baseline, not a severity or quality rating.","",
        "| Source | Observed state | Changed / comparable | Coverage | Latest LIM2 |","|---|---|---:|---:|---|"]
    for s in report["sources"]:
        x=s["timeline"][-1]
        lid=s["captures"][-1]["lim_id"] if x["captured"] else "not observed"
        compared=f"{x['changed']}/{x['known']} ({pct(x['distance'])}) | {x['known']}/{x['total']}" if x["total"] else "— | —"
        out.append(f"| {s['id']} | {LABELS[s['status']]} | {compared} | `{lid}` |")
    alignment=report.get("alignment")
    if alignment:
        r=alignment["required"]
        out+=["","## Goal alignment (explicit criteria)","",f"Goal: {_cell(alignment['goal_title'])}",
              f"Required criteria: {r['met']} met, {r['not_met']} unmet, {r['unknown']} unknown. Snapshot status: {alignment['status']}.",
              f"Goal contract SHA-256: `{alignment['goal_sha256']}`.", "",
              "| Criterion | State | Expected | Observed | Evidence type |","|---|---|---|---|---|"]
        for item in alignment["criteria"]:
            kind=item["evidence"]["evidence_kind"] if item.get("evidence") else "unavailable"
            out.append(f"| {_cell(item['label'])} | {item['state']} | {_cell(item['expected'])} | {_cell(item.get('observed'))} | {kind} |")
        out+=["",alignment["scope"],""]
    changes=changed_fields(report);files=report.get("file_changes")
    out+=["","## What changed (private report)",""]
    if files and (files["added"] or files["removed"]):
        out+=["| File | Change | Reviewed source |","|---|---|---|"]
        for kind in ("added","removed"):
            for row in files[kind]:
                out.append(f"| {_cell(row['path'])} | {kind} | {_cell(row['source']) if row['source'] else 'none, fields were not read'} |")
        out.append("")
        sides={"added":"observed","removed":"baseline"}
        rows=[(s,f) for s in report["sources"] if s["status"] in sides for f in s["fields"] if f[sides[s["status"]]] is not None]
        if rows:
            out+=["| Field in an added or removed file | Baseline | Observed |","|---|---|---|"]
            for s,f in rows:
                old,new=("no file",_cell(f["observed"])) if s["status"]=="added" else (_cell(f["baseline"]),"no file")
                out.append(f"| {_cell(s['id']+'/'+f['field'])} | {old} | {new} |")
            out.append("")
    if changes:
        out+=["| Source / field | Baseline | Observed |","|---|---|---|"]
        for row in changes:
            out.append(f"| {_cell(row['source']+'/'+row['field'])} | {_cell(row['baseline'])} | {_cell(row['observed'])} |")
    elif files_text(report):out.append("In files present in both versions, no comparable selected field differed.")
    else:out.append("No differences in comparable selected fields were established.")
    if files and not files["inventory_complete"]:out+=["","The list of known manifest filenames is incomplete. Files outside the reviewed sources may have been added or removed."]
    missing=unestablished(report)
    if missing:
        out+=["","## Not established","","No comparable value was recorded for these fields. The file may not declare the field, or LIM could not read it.","","| Source / field | No value in |","|---|---|"]
        out+=[f"| {_cell(field)} | {sides} |" for field,sides in missing[:40]]
        if len(missing)>40:out.append(f"| {len(missing)-40} more in report.json | |")
    out+=["","Full values, including unknown fields and source evidence, are in report.json.","",report["classification_scope"],""]
    return "\n".join(out)

def _short(text,limit):
    return text if len(text)<=limit else text[:limit-1]+"…"

def signal_svg(report,*,as_of=None,example=False):
    """Mobile-readable report overview. Aggregate counts only, no private values."""
    sources=report["sources"];n=len(sources);overdue,_=public_state(report,as_of)
    latest=report["batches"]-1;changed,known,total,gap=aggregate_at(sources,latest)
    ratio=changed/known if known else None
    files=files_text(report);incomplete=overdue or known<total or gap or any(s["status"]=="unknown" for s in sources)
    git_axis=report.get("axis")=="git_revision_order"
    # For long reports prioritize changed/incomplete sources, with explicit omitted count.
    indexed=list(enumerate(sources,1))
    indexed.sort(key=lambda t:(t[1]["status"] not in ("unknown","change_detected","persistent_drift","instability","added","removed"),t[0]))
    shown=indexed[:5];alignment=report.get("alignment");offset=80 if alignment else 0
    h=370+offset+len(shown)*68+(34 if n>len(shown) else 0)+36
    p=[f'<svg xmlns="http://www.w3.org/2000/svg" width="640" height="{h}" viewBox="0 0 640 {h}" role="img" aria-labelledby="title detail">',
       '<title id="title">LIM configuration changes</title>',
       f'<desc id="detail">{esc(report["project"])}. {changed} of {known} comparable fields differ from baseline, coverage {known}/{total}. A recorded change is not a fault or a severity score.</desc>',
       f'<rect x="1" y="1" width="638" height="{h-2}" rx="16" stroke="#cfdce6" stroke-width="2" fill="{BG}"/>',
       '<g font-family="system-ui, -apple-system, Segoe UI, sans-serif">',
       f'<text x="26" y="40" fill="{INK}" font-size="24" font-weight="700">LIM · Configuration changes</text>',
       f'<text x="26" y="72" fill="{MUTED}" font-size="19">{esc("Controlled example" if example else _short(report["project"],22))} · {report["batches"]} {"Git revisions" if git_axis else "measurements"} · {n} sources</text>',
       f'<text x="26" y="128" fill="{INK}" font-size="44" font-weight="700">{changed} / {known}</text>',
       f'<text x="614" y="111" text-anchor="end" fill="{INK}" font-size="23" font-weight="600">fields changed</text>',
       f'<text x="614" y="137" text-anchor="end" fill="{MUTED}" font-size="18">Coverage {known}/{total} · {pct(ratio)}</text>',
       f'<text x="26" y="166" fill="{COLORS["unknown"] if incomplete else MUTED}" font-size="19">{("STALE AT RENDER" if overdue else "Incomplete evidence"+(" · "+files if files else "") if incomplete else files+" · not a fault rating" if files else "Measured change, not a fault rating")}</text>',
       f'<line x1="26" y1="182" x2="614" y2="182" stroke="{GRID}"/>',
       f'<text x="26" y="{210+offset}" fill="{INK}" font-size="21" font-weight="600">{("GIT REVISION ORDER" if git_axis else "MEASUREMENT ORDER")}</text>']
    if alignment:
        r=alignment["required"];req=sum(r.values());status=alignment["status"]
        label={"criteria_met":"Required criteria met","not_supported":"Required criterion unmet","unknown":"Not established"}[status]
        color=BLUE if status=="criteria_met" else COLORS["unknown"]
        p.append(f'<rect x="26" y="190" width="588" height="66" rx="8" fill="#eef4f8" stroke="{GRID}"/>')
        p.append(f'<text x="40" y="216" fill="{INK}" font-size="21" font-weight="700">Goal alignment · {label}</text>')
        p.append(f'<text x="40" y="242" fill="{color}" font-size="19">{r["met"]}/{req} required met · {r["unknown"]} unknown · {r["not_met"]} unmet</text>')
    left,right,top,bottom=83,607,228+offset,319+offset
    for v in (0,.5,1):
        y=bottom-v*(bottom-top)
        p.append(f'<line x1="{left}" y1="{y:.1f}" x2="{right}" y2="{y:.1f}" stroke="{GRID}" stroke-width="1.5"/>')
        p.append(f'<text x="{left-10}" y="{y+6:.1f}" text-anchor="end" fill="{MUTED}" font-size="17">{int(v*100)}%</text>')
    first=max(0,latest-23);lastpoint=None
    for i in range(first,latest+1):
        ch,kn,to,g=aggregate_at(sources,i)
        x=left+(right-left)*(i-first)/max(1,latest-first)
        if kn:
            y=bottom-(ch/kn)*(bottom-top);complete=kn==to and not g
            # A stepped connector indicates discrete revision comparisons, not interpolated measurements.
            if complete and lastpoint is not None:p.append(f'<path d="M{lastpoint[0]:.1f},{lastpoint[1]:.1f} H{x:.1f} V{y:.1f}" fill="none" stroke="{BLUE}" stroke-width="3"/>')
            p.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.3" fill="{BLUE if complete else BG}" stroke="{BLUE if complete else COLORS["unknown"]}" stroke-width="2"/>')
            lastpoint=(x,y) if complete else None
        else:
            p.append(f'<text x="{x:.1f}" y="{bottom+7}" fill="{COLORS["unknown"]}" font-size="18" text-anchor="middle">×</text>');lastpoint=None
        if i==first or i==latest:
            p.append(f'<text x="{x:.1f}" y="{bottom+22}" text-anchor="{("start" if i==first else "end")}" fill="{MUTED}" font-size="17">{("Rev" if git_axis else "Obs")} {i+1}</text>')
    p.append(f'<line x1="26" y1="{356+offset}" x2="614" y2="{356+offset}" stroke="{GRID}"/>')
    for row,(index,source) in enumerate(shown):
        x=source["timeline"][-1];yy=389+offset+row*68
        color=COLORS[source["status"]];label=LABELS[source["status"]]
        p.extend([
            f'<text x="26" y="{yy}" fill="{INK}" font-size="23" font-weight="600">{esc(_short(source["id"],26))}</text>',
            f'<text x="614" y="{yy}" text-anchor="end" fill="{INK}" font-size="21" font-weight="600">{f"{x['changed']}/{x['known']}" if x["total"] else "—"}</text>',
            f'<text x="26" y="{yy+25}" fill="{color}" font-size="18">{label}</text>',
            f'<rect x="410" y="{yy+10}" width="204" height="10" rx="5" fill="#e1e9ef"/>',
            f'<rect x="410" y="{yy+10}" width="{204*(x["distance"] or 0):.2f}" height="10" rx="5" fill="{BLUE}"/>' if x["known"] else "",
        ])
        if x["known"]<x["total"]:p.append(f'<text x="614" y="{yy+43}" text-anchor="end" fill="{COLORS["unknown"]}" font-size="16">{x["known"]}/{x["total"]} comparable</text>')
        p.append(f'<line x1="26" y1="{yy+41}" x2="614" y2="{yy+41}" stroke="{GRID}" opacity=".65"/>')
    bottomtext=389+offset+len(shown)*68
    if n>len(shown):
        p.append(f'<text x="26" y="{bottomtext}" fill="{MUTED}" font-size="18">Showing {len(shown)}/{n} sources · full report below</text>')
        bottomtext+=30
    p.append(f'<text x="26" y="{h-17}" fill="{MUTED}" font-size="16">Measured {esc(report["latest_at"][:10])} · {esc(report["latest_at"][11:19])} UTC</text>')
    p.append('</g></svg>')
    return "\n".join(p)+"\n"


def badge_svg(report, *, as_of=None):
    """Compact snapshot. Expose only counts or a coverage qualifier."""
    sources = report["sources"]
    changed, known, total, gap = aggregate_at(sources, report["batches"]-1)
    color = BLUE
    added, removed = file_counts(report)
    if public_state(report, as_of)[0]:
        label, color = "stale", COLORS["unknown"]
    elif gap or known < total or not (known or added or removed) or any(s["status"]=="unknown" for s in sources):
        label, color = "incomplete", COLORS["unknown"]
    elif any(s["status"]=="baseline" for s in sources):
        label, color = "baseline", COLORS["baseline"]
    else:
        label = f"{changed}/{known} changed"
    short = f"Δ {changed}/{known}" if label.endswith(" changed") else label
    # A new or deleted file must stay visible, also when field coverage is incomplete.
    if added or removed:
        label += ", " + files_text(report).replace(" · ", ", ")
        short += "".join(f" {sign}{n}" for sign, n in (("+", added), ("−", removed)) if n) + (" file" if added + removed == 1 else " files")
    width = 39 + 7 * len(short)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="18" viewBox="0 0 {width} 18" role="img" aria-labelledby="title">
<title id="title">LIM snapshot: {label}</title>
<rect width="{width}" height="18" rx="3" fill="{color}"/>
<path fill="#555" d="M3 0H31V18H3Q0 18 0 15V3Q0 0 3 0Z"/>
<g fill="#fff" font-family="Verdana,DejaVu Sans,sans-serif" font-size="11" text-anchor="middle">
<text x="15.5" y="13">LIM</text><text x="{(width+31)/2}" y="13">{short}</text>
</g></svg>
"""
