"""Static, self-contained evidence graphic for a reviewed report; no remote badge service."""
from math import cos,sin,pi
from html import escape
from datetime import datetime,timezone,timedelta

COLORS={"baseline":"#7896ad","unchanged":"#51c7bc","change_detected":"#f0b765",
        "persistent_drift":"#ef7777","instability":"#be93e8","unknown":"#8391a9"}
LABELS={"baseline":"BASELINE","unchanged":"UNCHANGED","change_detected":"CHANGE SIGNAL",
        "persistent_drift":"PERSISTENT DRIFT","instability":"INSTABILITY","unknown":"INCOMPLETE"}

def esc(v):return escape(str(v),quote=True)

def pct(v):return "—" if v is None else f"{100*v:.0f}%"

def public_state(report,as_of=None):
    """No absolute claims from a static image. Mark overdue cadence at generation."""
    stamp=datetime.fromisoformat(report["latest_at"])
    now=as_of or datetime.now(timezone.utc)
    cadence=report["frequency"]
    overdue=cadence in ("hourly","daily") and now-stamp>timedelta(hours=1 if cadence=="hourly" else 24)
    return overdue,now.isoformat(timespec="seconds")

def aggregate_at(sources,i):
    points=[s["timeline"][i] for s in sources]
    changed=sum(x["changed"] for x in points);known=sum(x["known"] for x in points);total=sum(x["total"] for x in points)
    return changed,known,total,any(x["gap"] or not x["captured"] for x in points)

def report_markdown(report):
    out=[f'# LIM: {esc(report["project"])}',"",f'Latest batch: `{report["latest_at"]}` · {report["batches"]} batches.',"",
        "![LIM measured drift; see table for exact values](signal.svg)","",
        "| Source | Status | Changed / comparable | Coverage | Latest LIM2 |","|---|---|---:|---:|---|"]
    for s in report["sources"]:
        x=s["timeline"][-1]
        lid=s["captures"][-1]["lim_id"] if x["captured"] else "not observed"
        out.append(f"| {s['id']} | {LABELS[s['status']]} | {x['changed']}/{x['known']} ({pct(x['distance'])}) | {x['known']}/{x['total']} | `{lid}` |")
    out+=["","The chart counts changed comparable fields against the fixed baseline. Gray denotes missing/incomplete evidence; zero is not inferred. Full field values and evidence are in report.json.","",report["classification_scope"],""]
    return "\n".join(out)

def sector(cx,cy,r0,r1,a,b):
    def xy(r,t):return f"{cx+r*cos(t):.2f},{cy+r*sin(t):.2f}"
    arc=1 if b-a>pi else 0
    return f"M{xy(r0,a)} L{xy(r1,a)} A{r1},{r1} 0 {arc} 1 {xy(r1,b)} L{xy(r0,b)} A{r0},{r0} 0 {arc} 0 {xy(r0,a)} Z"

def signal_svg(report,*,as_of=None,example=False):
    """Aggregate only: no field values, paths, identities of people or external loads."""
    sources=report["sources"];n=len(sources);overdue,generated=public_state(report,as_of)
    latest=report["batches"]-1;changed,known,total,gap=aggregate_at(sources,latest)
    ratio=changed/known if known else None
    git_axis=report.get("axis")=="git_revision_order"
    if overdue or known<total or gap or any(s["status"]=="unknown" for s in sources):verdict="INCOMPLETE EVIDENCE"
    elif any(s["status"]=="persistent_drift" for s in sources):verdict="PERSISTENT DRIFT"
    elif any(s["status"]=="instability" for s in sources):verdict="INSTABILITY"
    elif any(s["status"]=="change_detected" for s in sources):verdict="CHANGE SIGNAL · NOT PERSISTENT DRIFT"
    elif all(s["status"]=="baseline" for s in sources):verdict="BASELINE ONLY"
    else:verdict="UNCHANGED"
    h=510+((n+1)//2)*34
    bg="#0c1421";ink="#edf5fc";muted="#a7b6c9";grid="#304556"
    # The report may be private. Rendering is local; publishing the aggregate requires opt-in.
    p=[f'<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="{h}" viewBox="0 0 1080 {h}" role="img" aria-labelledby="title detail">',
      '<title id="title">LIM measured drift signal</title>',
      f'<desc id="detail">{esc(report["project"])}; {changed} changed of {known} comparable fields; coverage {known} of {total}; last batch {esc(report["latest_at"])}. Gray means incomplete evidence. No semantic or runtime claim.</desc>',
      f'<rect width="1080" height="{h}" rx="16" fill="{bg}"/>',
      '<defs><pattern id="missing" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="6" height="6" fill="#192635"/><line x1="0" y1="0" x2="0" y2="6" stroke="#7990a6" stroke-width="2"/></pattern></defs>',
      '<g font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace">',
      f'<text x="40" y="46" fill="{ink}" font-size="26" font-weight="700">LIM / DRIFT SIGNAL</text>',
      f'<text x="40" y="72" fill="{muted}" font-size="14">{("CONTROLLED EXAMPLE" if example else "PROJECT "+esc(report["project"][:45]))} · {n} SOURCES · {report["batches"]} BATCHES</text>',
      f'<text x="1040" y="46" text-anchor="end" fill="{muted}" font-size="13">MEASURED {esc(report["latest_at"][:19])} UTC</text>',
      f'<text x="1040" y="72" text-anchor="end" fill="{COLORS["unknown"] if overdue or known<total or gap else muted}" font-size="14">{("STALE AT RENDER" if overdue else "INCOMPLETE COVERAGE" if known<total or gap else "CAPTURE SNAPSHOT")}</text>',
      f'<line x1="40" y1="91" x2="1040" y2="91" stroke="{grid}"/>',
      f'<text x="40" y="122" fill="{muted}" font-size="14">01 / {("GIT REVISION ORDER" if git_axis else "MEASUREMENT ORDER")}</text>',
      f'<text x="745" y="122" fill="{muted}" font-size="14">02 / SOURCE DISTANCE</text>',
      f'<text x="95" y="145" fill="{ink}" font-size="13">{changed}/{known} CHANGED · {verdict}</text>']
    cx,cy,r0,rmax=891,284,37,110
    for v in (.25,.5,.75,1):
        radius=r0+(rmax-r0)*v
        p.append(f'<circle cx="{cx}" cy="{cy}" r="{radius:.1f}" fill="none" stroke="{grid}" stroke-dasharray="3 4"/>')
        p.append(f'<text x="{cx+6}" y="{cy-radius+13:.1f}" font-size="10" fill="{muted}">{int(v*100)}</text>')
    for i,s in enumerate(sources):
        x=s["timeline"][-1];delta=2*pi/n;a=-pi/2+i*delta+min(.035,delta*.1);b=-pi/2+(i+1)*delta-min(.035,delta*.1)
        color=COLORS[s["status"]];p.append(f'<path d="{sector(cx,cy,r0,rmax,a,b)}" fill="#172533" stroke="{grid}" stroke-width="1"/>')
        if x["distance"] is not None:
            rr=r0+max(2,(rmax-r0)*x["distance"])
            p.append(f'<path d="{sector(cx,cy,r0,rr,a,b)}" fill="{color}" opacity=".92"/>')
        if x["known"]<x["total"] or s["status"]=="unknown" or overdue:
            p.append(f'<path d="{sector(cx,cy,rmax-9,rmax,a,b)}" fill="url(#missing)"/>')
        t=(a+b)/2;lab=rmax+16
        p.append(f'<text x="{cx+lab*cos(t):.1f}" y="{cy+lab*sin(t)+4:.1f}" text-anchor="middle" fill="{ink}" font-size="{9 if n>16 else 12}">{i+1:02d}</text>')
    p += [f'<text x="{cx}" y="{cy+1}" text-anchor="middle" fill="{ink}" font-size="24" font-weight="700">{pct(ratio)}</text>',
          f'<text x="{cx}" y="{cy+19}" text-anchor="middle" fill="{muted}" font-size="11">{changed}/{known} FIELDS</text>',
          f'<text x="745" y="463" fill="{muted}" font-size="12">Radius = changed / comparable</text>']
    left,right,top,bottom=95,700,164,421
    for v in (0,.25,.5,.75,1):
        y=bottom-v*(bottom-top)
        p.append(f'<line x1="{left}" y1="{y:.1f}" x2="{right}" y2="{y:.1f}" stroke="{grid}" stroke-dasharray="3 4"/>')
        p.append(f'<text x="{left-10}" y="{y+4:.1f}" text-anchor="end" fill="{muted}" font-size="11">{int(v*100)}%</text>')
    first=max(0,latest-23);lastpoint=None
    for i in range(first,latest+1):
        ch,kn,to,g=aggregate_at(sources,i)
        x=left+(right-left)*(i-first)/max(1,latest-first)
        if kn:
            y=bottom-(ch/kn)*(bottom-top);complete=kn==to and not g
            if complete and lastpoint is not None:p.append(f'<line x1="{lastpoint[0]:.1f}" y1="{lastpoint[1]:.1f}" x2="{x:.1f}" y2="{y:.1f}" stroke="#61c5e0" stroke-width="2.5"/>')
            p.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="{("#61c5e0" if complete else bg)}" stroke="{("#61c5e0" if complete else muted)}" stroke-width="2"/>')
            lastpoint=(x,y) if complete else None
        else:
            p.append(f'<text x="{x:.1f}" y="{bottom+14}" fill="{muted}" font-size="12" text-anchor="middle">×</text>');lastpoint=None
        if i==first or i==latest:
            p.append(f'<text x="{x:.1f}" y="{bottom+31}" text-anchor="{("start" if i==first else "end")}" fill="{muted}" font-size="11">{("REVISION" if git_axis else "BATCH")} {i+1}</text>')
    p += [f'<text x="95" y="476" fill="{muted}" font-size="12">Open dots = partial · gaps not connected · coverage {known}/{total}</text>',
          f'<line x1="40" y1="488" x2="1040" y2="488" stroke="{grid}"/>']
    for i,s in enumerate(sources):
        x=s["timeline"][-1];col=i%2;row=i//2;xx=40+col*508;yy=512+34*row
        p += [f'<text x="{xx}" y="{yy}" fill="{COLORS[s["status"]]}" font-size="14" font-weight="700">{i+1:02d}</text>',
              f'<text x="{xx+31}" y="{yy}" fill="{ink}" font-size="13">{esc(s["id"][:19])}</text>',
              f'<text x="{xx+215}" y="{yy}" fill="{COLORS[s["status"]]}" font-size="11">{LABELS[s["status"]]}</text>',
              f'<text x="{xx+485}" y="{yy}" text-anchor="end" fill="{ink}" font-size="12">{pct(x["distance"])} · {x["known"]}/{x["total"]}</text>']
        points=s["timeline"][-12:];previous=None
        for j,t in enumerate(points):
            px=xx+340+j*7;py=yy-2-(t["distance"] or 0)*13
            complete=t["distance"] is not None and t["known"]==t["total"] and not t["gap"] and t["captured"]
            if complete and previous is not None:p.append(f'<line x1="{previous[0]:.1f}" y1="{previous[1]:.1f}" x2="{px:.1f}" y2="{py:.1f}" stroke="{COLORS[s["status"]]}" stroke-width="1.8"/>')
            if t["distance"] is not None:p.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="1.8" fill="{COLORS[s["status"]] if complete else bg}" stroke="{muted}"/>')
            previous=(px,py) if complete else None
    p.append('</g></svg>')
    return "\n".join(p)+"\n"
