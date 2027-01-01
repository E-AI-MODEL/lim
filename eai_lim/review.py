"""Render proposed semantic bindings locally. Decisions never change the registry."""
import argparse
from html import escape
from pathlib import Path
import json
from project_config import bounded_read, parse, hash_json, name
from semantic_registry import reg, CONTRACTS, CONCEPTS


def review(items):
    if not isinstance(items,list) or not 1 <= len(items) <= 128:
        raise ValueError("expected 1 to 128 proposals")
    seen, changes = set(), []
    for item in items:
        if not isinstance(item,dict) or set(item) != {"contract","path","concept","layer","kind"}:
            raise ValueError("expected contract, path, concept, layer and kind")
        for value in item.values():
            name(value)
        contract, path, target = item["contract"], item["path"], item["concept"]
        if contract not in CONTRACTS or target not in CONCEPTS or (contract,path) in seen:
            raise ValueError("unknown contract, unknown concept or duplicate path")
        seen.add((contract,path))
        old = CONTRACTS[contract].get(path)
        signature = (item["layer"],item["kind"])
        blocked = signature != CONCEPTS[target][:2] or (old is not None and signature != CONCEPTS[old][:2])
        status = "blocked" if blocked else "same" if old == target else "proposal"
        changes.append(dict(item,previous=old,status=status,meaning=CONCEPTS[target][2]))
    return {"registry":hash_json(reg),"proposal":hash_json(items),"rows":changes}


def render(report):
    rows = []
    for i,r in enumerate(report["rows"]):
        def cell(key):
            return escape(r[key] or "(unmapped)")
        options = ('<select aria-label="Decision '+str(i+1)+'"><option>pending</option>'
                   '<option>accept for review</option><option>reject</option></select>'
                   if r["status"]=="proposal" else "")
        rows.append(f"""<tr><td>{cell('contract')}<br><b>{cell('path')}</b>
        <td>{cell('previous')}<td>{cell('concept')}<br>{cell('meaning')}
        <td>{cell('layer')} / {cell('kind')}<td>{cell('status')} {options}</tr>""")
    data = json.dumps(report).replace("<",r"\u003c")
    return """<!doctype html><meta charset=utf-8><title>LIM mapping review</title>
<style>body{font:16px system-ui;margin:4%;color:#163346}table{border-collapse:collapse}
td,th{padding:14px;text-align:left;border-bottom:1px solid #ccd}
td:nth-child(3){background:#e8f6f2}button,select{padding:8px;margin:8px 0}</style>
<h1>Review field mappings</h1><p>Proposal only. Check meaning, units and source scope.
Exporting decisions leaves the registry unchanged.</p>
<table><thead><tr><th>Source<th>Current<th>Proposed<th>Layer / type<th>Decision</tr></thead>
<tbody>""" + "".join(rows) + """</tbody></table>
<button id="save">Export decisions</button>
<script>const report=""" + data + """;
document.querySelector('#save').onclick=()=>{
 const rows=Array.from(document.querySelectorAll('tbody tr'));
 const decisions=report.rows.map((r,i)=>({...r,decision:rows[i].querySelector('select')?.value||r.status}));
 const a=document.createElement('a');
 a.href=URL.createObjectURL(new Blob([JSON.stringify({...report,rows:decisions},null,2)],{type:'application/json'}));
 a.download='lim-review.json'; a.click(); setTimeout(()=>URL.revokeObjectURL(a.href),1000);
}</script>"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("proposal",type=Path)
    parser.add_argument("--out",type=Path,required=True)
    args = parser.parse_args()
    try:
        page = render(review(parse(bounded_read(args.proposal))))
        with args.out.open("x", encoding="utf-8") as file:
            file.write(page)
    except (OSError,ValueError,TypeError) as exc:
        parser.error(str(exc))
