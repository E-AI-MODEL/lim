"""Reviewed public snapshot adapters; only factual, non-personal scalar projections.

Source-specific entity keys preserve temporal comparability. Repeated collection
buckets are explicit observations, not newly discovered source versions.
"""
from datetime import datetime, timezone, date
from decimal import Decimal, InvalidOperation
import json
import math
import re

PANEL_SOURCES={
 "usgs-earthquakes": {
  "repo":"usgs/earthquakes", "contract":"usgs-event-revision-v1", "evidence_kind":"reported_event_snapshot",
  "url":"https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/all_day.geojson","cadence":"hour","max_rows":150,
  "credit":"U.S. Geological Survey — USGS-origin network events (net=us), numerical metadata only",
  "terms":"https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits",
  "docs":"https://earthquake.usgs.gov/earthquakes/feed/v1.0/geojson.php",
 },
 "noaa-water-stations": {
  "repo":"noaa/water-stations","contract":"noaa-station-configuration-v1","evidence_kind":"declared_station_snapshot",
  "url":"https://api.tidesandcurrents.noaa.gov/mdapi/prod/webapi/stations.json?type=waterlevels&units=metric","cadence":"day","max_rows":500,
  "credit":"NOAA Center for Operational Oceanographic Products and Services (CO-OPS), station metadata",
  "terms":"https://oceanservice.noaa.gov/disclaimer.html","docs":"https://api.tidesandcurrents.noaa.gov/mdapi/prod/",
 },
 "treasury-debt": {
  "repo":"us-treasury/debt-to-penny","contract":"treasury-debt-record-v1","evidence_kind":"reported_accounting_snapshot",
  "url":"https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v2/accounting/od/debt_to_penny?sort=-record_date&page%5Bsize%5D=100&fields=record_date,tot_pub_debt_out_amt,debt_held_public_amt,intragov_hold_amt","cadence":"day","max_rows":100,
  "credit":"U.S. Department of the Treasury, Bureau of the Fiscal Service — Debt to the Penny",
  "terms":"https://fiscaldata.treasury.gov/about-us/","docs":"https://fiscaldata.treasury.gov/api-documentation/",
 },
}
REG_KEYS=("repo","contract","evidence_kind","cadence","max_rows","credit","terms","docs")
PANEL_HOSTS=("earthquake.usgs.gov","api.tidesandcurrents.noaa.gov","api.fiscaldata.treasury.gov")
UID=re.compile(r"us[a-z0-9]{3,30}\Z")
STATION=re.compile(r"\d{7}\Z")
DECIMAL=re.compile(r"(?:0|[1-9]\d{0,18})\.\d{2}\Z")
MAGTYPE=re.compile(r"[A-Za-z0-9]{1,14}\Z")

def registry_sources():
    return [{"id":k,"kind":"public_snapshot",**{x:v[x] for x in REG_KEYS}} for k,v in PANEL_SOURCES.items()]

def validate_source(s):
    allowed=PANEL_SOURCES.get(s["id"])
    if allowed is None or s!= {"id":s["id"],"kind":"public_snapshot",**{x:allowed[x] for x in REG_KEYS}}:
        raise ValueError("unapproved panel source or parameters")

def bucket(s,stamp):
    dt=datetime.fromisoformat(stamp).astimezone(timezone.utc)
    return dt.strftime("%Y-%m-%dT%H") if s["cadence"]=="hour" else dt.strftime("%Y-%m-%d")

def number(v,lo,hi):
    if v is None:return None
    if type(v) not in (int,float) or not math.isfinite(v) or not lo<=v<=hi:raise ValueError("invalid numeric field")
    return v

def boolean(v):
    if v is None:return None
    if type(v) is not bool:raise ValueError("invalid flag")
    return v

def instant(v):
    if type(v) is not int or v<0:raise ValueError("invalid source timestamp")
    return datetime.fromtimestamp(v/1000,timezone.utc).isoformat(timespec="microseconds")

def date_value(v):
    if not isinstance(v,str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}",v):raise ValueError("invalid source date")
    date.fromisoformat(v)
    return v

def money(v):
    if v is None:return None
    if not isinstance(v,str) or not DECIMAL.fullmatch(v):raise ValueError("invalid exact USD value")
    Decimal(v)
    return v

USGS_FIELDS=("reported/magnitude","reported/depth_km","reported/longitude_deg","reported/latitude_deg","reported/status","reported/magnitude_type")
NOAA_FLAGS=("tidal","greatlakes","forecast","outlook","nonNavigational","observedst","stormsurge")
NOAA_FIELDS=tuple("declared/"+k for k in NOAA_FLAGS)+("declared/latitude_deg","declared/longitude_deg")
TREASURY_FIELDS=("reported/total_debt_usd","reported/public_held_usd","reported/intragovernmental_usd")

def validate_fields(s,loc,fields):
    if not isinstance(fields,dict):raise ValueError("invalid panel fields")
    sid=s["id"]
    if sid=="usgs-earthquakes":
        if not UID.fullmatch(loc) or set(fields)!=set(USGS_FIELDS):raise ValueError("invalid USGS projection")
        for key,lo,hi in zip(USGS_FIELDS[:4],[-3,-20,-180,-90],[12,1000,180,90]):number(fields[key],lo,hi)
        if fields[USGS_FIELDS[4]] not in (None,"automatic","reviewed","deleted"):raise ValueError("invalid event status")
        kind=fields[USGS_FIELDS[5]]
        if kind is not None and (not isinstance(kind,str) or not MAGTYPE.fullmatch(kind)):raise ValueError("invalid magnitude type")
    elif sid=="noaa-water-stations":
        if not STATION.fullmatch(loc) or set(fields)!=set(NOAA_FIELDS):raise ValueError("invalid NOAA projection")
        for key in NOAA_FIELDS[:-2]:boolean(fields[key])
        number(fields[NOAA_FIELDS[-2]],-90,90);number(fields[NOAA_FIELDS[-1]],-180,180)
    elif sid=="treasury-debt":
        date_value(loc)
        if set(fields)!=set(TREASURY_FIELDS):raise ValueError("invalid treasury projection")
        for key in TREASURY_FIELDS:money(fields[key])
    else:raise ValueError("unknown source")
    if all(v is None for v in fields.values()):raise ValueError("empty observed panel projection")

def project_rows(s,raw):
    d=json.loads(raw);sid=s["id"];rows=[]
    if sid=="usgs-earthquakes":
        features=d.get("features")
        if d.get("type")!="FeatureCollection" or not isinstance(features,list) or d.get("metadata",{}).get("count")!=len(features):raise ValueError("invalid USGS feed")
        for f in features:
            p=f.get("properties",{})
            if p.get("net")!="us" or p.get("type")!="earthquake":continue
            geom=f.get("geometry",{})
            a=geom.get("coordinates")
            if geom.get("type")!="Point" or not isinstance(a,list) or len(a)!=3:raise ValueError("bad event coordinates")
            fields=dict(zip(USGS_FIELDS,[p.get("mag"),a[2],a[0],a[1],p.get("status"),p.get("magType")]))
            rows.append((f["id"],fields,instant(p["updated"])))
    elif sid=="noaa-water-stations":
        stations=d.get("stations")
        if not isinstance(stations,list) or not stations or d.get("count")!=len(stations):raise ValueError("invalid NOAA station listing")
        for x in stations:
            fields={"declared/"+k:x.get(k) for k in NOAA_FLAGS}
            fields.update({"declared/latitude_deg":x.get("lat"),"declared/longitude_deg":x.get("lng")})
            rows.append((x["id"],fields,None))
    elif sid=="treasury-debt":
        data=d.get("data")
        if not isinstance(data,list) or not data or not isinstance(d.get("meta"),dict):raise ValueError("invalid Treasury response")
        for x in data:
            # Date is the fixed accounting record, not publication time.
            fields=dict(zip(TREASURY_FIELDS,[x.get("tot_pub_debt_out_amt"),x.get("debt_held_public_amt"),x.get("intragov_hold_amt")]))
            rows.append((date_value(x["record_date"]),fields,None))
    else:raise ValueError("unknown panel")
    if len(rows)>s["max_rows"] or len({x[0] for x in rows})!=len(rows):raise ValueError("panel size or duplicate entity")
    for loc,fields,_ in rows:validate_fields(s,loc,fields)
    return sorted(rows,key=lambda x:x[0])

def panel_collect(s,seen_documents,client,record,sha,utc):
    validate_source(s)
    stamp=utc();period=bucket(s,stamp);prefix="snapshot:"+period+":"
    if any(sid==s["id"] and doc.startswith(prefix) for sid,doc in seen_documents):
        return [],1
    raw=client.fetch(PANEL_SOURCES[s["id"]]["url"])
    rows=project_rows(s,raw)
    # Scope is a fixed entity. revision = first 40 hex of full retrieved SHA-256,
    # not a publisher git commit. The whole digest is retained independently.
    digest=sha(raw);stamp=utc()
    # Do not silently equate a cross-bucket fetch with the requested snapshot.
    if bucket(s,stamp)!=period:raise ValueError("collection crossed bucket boundary")
    return [record(s,revision=digest[:40],locator=loc,document_key=prefix+loc,
                  raw_sha=digest,fields=fields,observed_at=stamp,source_time=source_time)
            for loc,fields,source_time in rows],0

def panel_report(records):
    """Compare actual same-entity consecutive capture buckets; no imputed gaps.

    A field change is a change in a published record, not necessarily
    process drift or a substantive scientific anomaly.
    """
    from collections import defaultdict, Counter
    from datetime import timedelta
    grouped=defaultdict(list)
    for r in records:
        if r["source_id"] in PANEL_SOURCES:
            grouped[(r["source_id"],r["scope"],r["method"])].append(r)
    totals={sid:Counter(observations=0,entities=0,repeat_entities=0,comparable_pairs=0,
                        changed_pairs=0,unchanged_pairs=0,unknown_pairs=0,gap_pairs=0,
                        known_field_changes=0,unknown_field_pairs=0,
                        fully_observed_series_ge5=0) for sid in PANEL_SOURCES}
    examples=[]
    for (sid,scope,method),rows in sorted(grouped.items()):
        s=PANEL_SOURCES[sid];c=totals[sid];c["observations"]+=len(rows);c["entities"]+=1
        c["repeat_entities"]+=len(rows)>1
        rows=sorted(rows,key=lambda x:x["observed_at"])
        step=timedelta(hours=1) if s["cadence"]=="hour" else timedelta(days=1)
        fmt="%Y-%m-%dT%H" if s["cadence"]=="hour" else "%Y-%m-%d"
        consecutive=True
        for a,b in zip(rows,rows[1:]):
            ba=datetime.strptime(bucket(s,a["observed_at"]),fmt);bb=datetime.strptime(bucket(s,b["observed_at"]),fmt)
            if bb-ba!=step:
                consecutive=False;c["gap_pairs"]+=1;continue
            common=set(a["fields"])|set(b["fields"])
            known=[k for k in sorted(common) if a["fields"].get(k) is not None and b["fields"].get(k) is not None]
            unknown=len(common)-len(known);c["unknown_field_pairs"]+=unknown
            changed=[k for k in known if a["fields"][k]!=b["fields"][k]]
            if changed:
                c["changed_pairs"]+=1;c["known_field_changes"]+=len(changed)
                if len(examples)<20:examples.append({"source_id":sid,"scope":scope,"before":a["id"],"after":b["id"],"changed_fields":changed,"unknown_fields":unknown})
            elif unknown:
                c["unknown_pairs"]+=1
            else:
                c["unchanged_pairs"]+=1
            c["comparable_pairs"]+=1
        if consecutive and len(rows)>=5 and all(all(v is not None for v in x["fields"].values()) for x in rows):c["fully_observed_series_ge5"]+=1
    return {"meaning":"Observed changes in published fields; no cause, runtime, scientific anomaly or process drift inferred.",
            "sources":{k:dict(v) for k,v in totals.items()},"examples":examples}
