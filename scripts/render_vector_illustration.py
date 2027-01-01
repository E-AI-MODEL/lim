"""Generate the README vector graphic from a real, published observation and benchmark."""
import json, sys
from pathlib import Path
from xml.sax.saxutils import escape
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from lim_vector import VectorStore, decode_ids

record=json.loads((ROOT/'vector-evidence/visual-example.json').read_text())
benchmark=json.loads((ROOT/'vector-evidence/benchmark.json').read_text())['results'][1]
store=VectorStore()
lim=store.add_projection(scope=record['scope'],method=record['method'],observation_id=record['id'],observed_at=record['observed_at'],fields=record['fields'],source_sha=record['source_sha256'])
raw,known=store.db.execute('select vector,known_count from state').fetchone()
tokens=decode_ids(raw)
assert store.read(lim)['fields']==record['fields']
parts=lim.split('.')
deps=record['fields']['declared/dependencies']
a=[]
def rect(x,y,w,h,fill,rx=12,stroke=None):
    a.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}"'+(f' stroke="{stroke}"' if stroke else '')+'/>')
def txt(x,y,s,size=17,fill='#dceaf2',wt=400,mono=False):
    a.append(f'<text x="{x}" y="{y}" font-family="{"monospace" if mono else "system-ui,Arial,sans-serif"}" font-size="{size}" fill="{fill}" font-weight="{wt}">{escape(str(s))}</text>')
def line(x1,y1,x2,y2,c='#355666'):
    a.append(f'<path d="M{x1} {y1}L{x2} {y2}" stroke="{c}" stroke-width="1.5" fill="none"/>')
a.append('<svg xmlns="http://www.w3.org/2000/svg" width="1440" height="940" viewBox="0 0 1440 940" role="img" aria-labelledby="title desc"><title id="title">LIM vectorization: one actual npm release observation</title><desc id="desc">The original public record contains 21 dependency specifications and metadata. LIM dictionary coding yields five 32-bit token IDs and two known fields. The LIM2 code separates system, method, state and measurement. The synthetic 10,000-record comparison measures 75.9 percent lower storage than readable text.</desc><defs><linearGradient id="bg" x2="1" y2="1"><stop stop-color="#08121c"/><stop offset="1" stop-color="#102431"/></linearGradient><marker id="arrow" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto"><path d="M0 0L7 3.5L0 7Z" fill="#6ce6d0"/></marker></defs>')
rect(0,0,1440,940,'url(#bg)',22)
txt(54,48,'LIM  /  VECTOR REPRESENTATION',17,'#70e6cc',750)
txt(52,101,'A long record. A compact, searchable state.',43,'#f1f8fb',750)
txt(55,135,'Actual external npm metadata · express 3.21.2 · observed 1 January 2027',19,'#9fb5bd')
# Paper: the actual projected record, rendered in human-readable form.
a.append('<path d="M56 172H631L675 216V662H56Z" fill="#eaf1ed"/><path d="M631 172V216H675" stroke="#859997" fill="#cadbd7"/>')
txt(77,202,'01  /  SOURCE-BOUND REPORT',14,'#287869',750)
txt(77,235,'express@3.21.2',27,'#122b33',750)
line(77,249,651,249,'#a1b5b5')
txt(77,273,'Declared dependencies (21 distinct name/version pairs)',16,'#466068',650)
for i,(name,version) in enumerate(deps):
    col=i//11;row=i%11;x=77+col*290;y=300+row*23
    txt(x,y,name,15,'#173440',400,True)
    txt(x+209,y,version,15,'#177c71',700,True)
line(77,549,650,549,'#a1b5b5')
txt(77,576,'Node engine',16,'#466068');txt(263,576,record['fields']['declared/node_engine_range'],16,'#173440',650,True)
txt(77,601,'Install script · optional deps · peer deps',15,'#466068')
txt(77,624,'unknown / unknown / unknown  (null)',15,'#96632e',650,True)
txt(77,645,'Source revision  '+record['revision'][:20]+'…',13,'#466068',400,True)
# Open, unboxed transformation. Field-level dictionary tokens advance toward the packed vector.
a.append('<path d="M678 316C704 316 706 260 739 260M678 371C705 371 708 308 739 308M678 426C705 426 707 356 739 356M678 482C704 482 708 404 739 404M678 537C704 537 708 452 739 452" fill="none" stroke="#6ce6d0" stroke-opacity=".65" stroke-width="1.7" marker-end="url(#arrow)"/>')
txt(750,202,'02  /  DICTIONARY-CODED STATE',15,'#70e6cc',750)
txt(750,229,'Field/value token',17,'#d9e8e9',650)
labels=['dependencies (21 pairs)','install-script flag','Node engine range','optional dependencies','peer dependencies']
for i,(tok,label) in enumerate(zip(tokens,labels)):
    yy=245+i*48
    rect(750,yy,39,30,'#1c554f' if i in (0,2) else '#283846',4)
    txt(762,yy+22,tok,17,'#93f1db' if i in (0,2) else '#e5b97f',700,True)
    txt(806,yy+21,label,18,'#e1ecee',450)
    txt(1242,yy+21,'KNOWN' if i in (0,2) else 'UNKNOWN',13,'#70e6cc' if i in (0,2) else '#e5b97f',650)
line(750,482,1384,482)
txt(750,509,'PACKED UINT32',14,'#70e6cc',700)
for i,tok in enumerate(tokens):
    x=750+i*67;rect(x,522,56,52,'#122e3c',5,'#4e8d8c' if i in (0,2) else '#405761');txt(x+20,555,tok,23,'#e8f4f7',700,True)
txt(1115,561,f'{len(raw)} bytes',38,'#78e6d0',750)
txt(750,602,f'{known} known fields · {len(tokens)-known} unknown',19,'#e1ecee',600)
txt(750,626,'Fresh one-record index; dictionary + source receipt are retained.',15,'#9fb5bd')
txt(750,650,'20 bytes = packed state only. Full field recovery verified.',15,'#70e6cc',650)
# One literal identifier, laid out as segments without the appearance of an application dashboard.
line(54,684,1386,684)
txt(55,715,'03  /  LIM2 IDENTIFIER',15,'#70e6cc',750)
txt(55,745,'Each complete segment narrows the lookup',19,'#d9e8e9',650)
for x,l,v in [(55,'SYSTEM',parts[1]),(376,'METHOD',parts[2]),(697,'MEASUREMENT',parts[4])]:
    txt(x,777,l,13,'#9fb5bd',700);txt(x,799,v,14,'#edf6f6',500,True)
txt(55,830,'STATE FINGERPRINT',13,'#9fb5bd',700);txt(230,830,parts[3],16,'#edf6f6',500,True)
line(54,849,1386,849)
sizes=benchmark['size_bytes']; text=sizes['readable_text_reports']; vector=sizes['vector_database']; saving=(1-vector/text)*100
txt(55,879,'10,000 SYNTHETIC RECORDS / SAME PROJECTED FIELDS',14,'#a5bac6',750)
txt(55,909,f'{text/1e6:.2f} MB text',19,'#edf6f6',650)
rect(258,891,290,18,'#7594a2',4);rect(564,891,290*vector/text,18,'#70e6cc',4)
txt(658,909,f'{vector/1e6:.2f} MB vector DB',19,'#edf6f6',650)
txt(1150,911,f'−{saving:.1f}%',38,'#70e6cc',750)
a.append('</svg>')
(ROOT/'assets/lim-vectorization.svg').write_text('\n'.join(a)+'\n')
print(lim,raw.hex(),f'{saving:.1f}%',len(deps))
store.close()

# Four actual public Action versions yield three exact clusters.
records=json.loads((ROOT/'vector-evidence/visual-cluster-example.json').read_text())
s=VectorStore()
codes=[s.add_projection(scope=r['scope'],method=r['method'],observation_id=r['id'],observed_at=r['observed_at'],fields=r['fields'],source_sha=r['source_sha256']) for r in records]
clusters=[c.rsplit('.',1)[0] for c in codes]
assert clusters[0]==clusters[1] and len(set(clusters))==3
hits={x['cluster']:x['similarity'] for x in s.nearest(clusters[0])}
assert hits=={clusters[0]:1.0,clusters[2]:1/3} and clusters[3] not in hits
a=['<svg xmlns="http://www.w3.org/2000/svg" width="1440" height="510" viewBox="0 0 1440 510" role="img" aria-labelledby="title desc"><title id="title">LIM multidimensional cluster retrieval</title><desc id="desc">Four actual releases form three exact states. Two older release states score one-third and zero against the query state. A zero-overlap state is not returned.</desc><defs><linearGradient id="bg" x2="1" y2="1"><stop stop-color="#08121c"/><stop offset="1" stop-color="#102431"/></linearGradient></defs>']
rect(0,0,1440,510,'url(#bg)',22)
txt(54,48,'LIM  /  MULTIDIMENSIONAL RETRIEVAL',17,'#70e6cc',750)
txt(52,100,'Four releases. Three distinct states.',43,'#f1f8fb',750)
txt(55,135,'Actual declared configurations of actions/upload-artifact · same scope and method',19,'#9fb5bd')
line(54,161,1386,161)
txt(55,190,'OBSERVATIONS',14,'#70e6cc',750)
txt(392,190,'FOUR CATEGORICAL AXES',14,'#70e6cc',750)
txt(1064,190,'JACCARD vs A',14,'#70e6cc',750)
axes=[('declared/runtime/action','node24'),('declared/runtime/action','node20'),('declared/entrypoint/action','dist/upload/index.js'),('declared/entrypoint/action','dist/index.js')]
for x,label in [(392,'node24'),(540,'node20'),(688,'upload/index.js'),(868,'index.js')]:txt(x,222,label,16,'#a5bac6',500,True)
for i,(label,r) in enumerate([('A · v7.0.2 / v7.0.1',records[0]),('B · v5.0.0',records[2]),('C · v4.2.0',records[3])]):
    y=254+i*65
    txt(55,y+7,label,20,'#e5f2f7',650)
    for x,(key,val) in zip([431,579,755,906],axes):
        match=r['fields'][key]==val
        a.append(f'<circle cx="{x}" cy="{y}" r="16" stroke="#61ddc4" fill="#61ddc4" stroke-width="1.5"/>' if match else f'<circle cx="{x}" cy="{y}" r="16" stroke="#56707e" fill="none" stroke-width="1.5"/>')
        txt(x-5,y+6,'1' if match else '0',16,'#10323b' if match else '#91a9b5',700,True)
    result=['1.000 · exact','0.333 · related','0.000 · excluded'][i]
    rect(1064,y-11,225,12,'#233c49',6)
    if i<2:rect(1064,y-11,225*[1,1/3][i],12,'#70e6cc',6)
    txt(1064,y+24,result,15,'#80e5d3' if i<2 else '#e7b773',650)
    line(54,y+33,1386,y+33,'#263f4c')
txt(55,460,'The two observations of A share a single state vector, with distinct source receipts.',17,'#d9e8e9',650)
txt(55,487,'Token IDs are categorical, not distances. Score = shared known features / union of known features.',16,'#a5bac6')
a.append('</svg>')
(ROOT/'assets/lim-clusters.svg').write_text('\n'.join(a)+'\n')
s.close()
