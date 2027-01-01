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
a.append('<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="920" viewBox="0 0 1200 920" role="img" aria-labelledby="title desc"><title id="title">LIM vectorization: one actual npm release observation</title><desc id="desc">The original public record contains 21 dependency specifications and metadata. LIM dictionary coding yields five 32-bit token IDs and two known fields. The LIM2 code separates system, method, state and measurement. The synthetic 10,000-record comparison measures 75.9 percent lower storage than readable text.</desc>')
rect(0,0,1200,920,'#0c1824',24)
txt(38,40,'LIM  /  VECTOR INDEX',16,'#65e0cb',750)
txt(38,81,'From a report to a reusable state.',35,'#f1f8fb',750)
txt(40,111,'Actual external npm metadata · express 3.21.2 · observed 1 January 2027',17,'#a5bac6')
rect(38,137,534,514,'#142839',16,'#294756')
rect(600,137,562,514,'#142839',16,'#294756')
txt(57,169,'01   SOURCE-BOUND REPORT',15,'#68e0ca',750)
txt(57,198,'express@3.21.2',23,'#f2f7fa',700)
txt(57,223,'Declared dependencies (21)',16,'#a8c0ce',650)
for i,(name,version) in enumerate(deps):
    col=i//11;row=i%11;x=57+col*254;y=251+row*23
    txt(x,y,name,14,'#deedf3',400,True)
    txt(x+181,y,version,14,'#7fe4cf',600,True)
line(57,504,552,504)
txt(57,527,'Node engine',15,'#a5bac6');txt(222,527,record['fields']['declared/node_engine_range'],15,'#e5f5fb',600,True)
for i,(name,key) in enumerate([('Install script','declared/install_script_flag'),('Optional deps','declared/optional_dependencies'),('Peer deps','declared/peer_dependencies')]):
    y=550+i*23;txt(57,y,name,15,'#a5bac6');txt(222,y,'unknown (null)',15,'#e7b773',500,True)
txt(57,629,'Source revision  '+record['revision'][:20]+'…',13,'#a5bac6',400,True)
txt(619,169,'02   DICTIONARY-CODED STATE',15,'#68e0ca',750)
labels=['dependencies (21 pairs)','install-script flag','Node engine range','optional dependencies','peer dependencies']
for i,(tok,label) in enumerate(zip(tokens,labels)):
    yy=198+i*43
    rect(619,yy,40,33,'#1d4c50' if i in (0,2) else '#293747',7)
    txt(632,yy+22,tok,17,'#80e5d3' if i in (0,2) else '#e7b773',700,True)
    txt(672,yy+22,label,16,'#e2edf2',500)
    txt(1023,yy+22,'KNOWN' if i in (0,2) else 'UNKNOWN',13,'#80e5d3' if i in (0,2) else '#e7b773',650)
line(619,413,1143,413)
txt(619,438,'Packed little-endian uint32 vector',16,'#a5bac6',600)
for i,tok in enumerate(tokens):
    x=619+i*64;rect(x,451,56,48,'#0a1c29',7,'#3b777c' if i in (0,2) else '#415364');txt(x+20,482,tok,21,'#e8f4f7',700,True)
txt(966,481,f'{len(raw)} bytes',23,'#6ce0cc',750)
txt(619,525,f'{known} known fields; {len(tokens)-known} unknown',17,'#d9e8ef',600)
txt(619,550,'Actual IDs in a fresh one-record index.',14,'#a5bac6')
txt(619,573,'Dictionary + source receipt remain stored.',15,'#a5bac6')
txt(619,596,'The 20 bytes are the state vector only, not the database.',14,'#a5bac6')
txt(619,629,'Exact recovery of all five fields verified.',15,'#68e0ca',650)
rect(38,669,1124,125,'#102231',16,'#294756')
txt(57,698,'03   LIM2 IDENTIFIER  /  same scope + method + state reconnects records',15,'#68e0ca',750)
# split the literal ID by its complete segments, retaining every hex character.
positions=[(57,726,'SYSTEM',parts[1]),(340,726,'METHOD',parts[2]),(623,726,'MEASUREMENT',parts[4])]
for x,y,l,v in positions:
    txt(x,y,l,12,'#9bb2bd',700);txt(x,y+21,v,12,'#e5f2f7',500,True)
txt(57,773,'STATE',12,'#9bb2bd',700);txt(135,773,parts[3],15,'#e5f2f7',500,True)
rect(38,812,1124,86,'#e3f1f1',14)
sizes=benchmark['size_bytes']; text=sizes['readable_text_reports']; vector=sizes['vector_database']; saving=(1-vector/text)*100
txt(56,840,'SYNTHETIC BENCHMARK · 10,000 records, same projected fields',14,'#244553',750)
txt(56,874,f'{text/1e6:.2f} MB text',19,'#153343',700)
rect(260,856,210,22,'#446f83',5);rect(483,856,210*vector/text,22,'#148b83',5)
txt(709,874,f'{vector/1e6:.2f} MB vector DB',19,'#153343',700)
txt(981,874,f'−{saving:.1f}%',26,'#08776e',750)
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
a=['<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="420" viewBox="0 0 1200 420" role="img" aria-labelledby="title desc"><title id="title">LIM multidimensional cluster retrieval</title><desc id="desc">Four actual releases form three exact states. Two older release states score one-third and zero against the query state. A zero-overlap state is not returned.</desc>']
rect(0,0,1200,420,'#0c1824',24)
txt(38,39,'LIM  /  MULTIDIMENSIONAL RETRIEVAL',16,'#65e0cb',750)
txt(38,79,'Four releases. Three distinct states.',31,'#f1f8fb',750)
txt(39,108,'Actual declared configurations of actions/upload-artifact · same scope and method',17,'#a5bac6')
rect(38,127,1124,244,'#142839',16,'#294756')
txt(57,155,'OBSERVATIONS',13,'#68e0ca',750)
txt(297,155,'CATEGORICAL AXES (ONE-HOT)',13,'#68e0ca',750)
txt(966,155,'JACCARD vs A',13,'#68e0ca',750)
axes=[('declared/runtime/action','node24'),('declared/runtime/action','node20'),('declared/entrypoint/action','dist/upload/index.js'),('declared/entrypoint/action','dist/index.js')]
for x,label in [(302,'node24'),(452,'node20'),(602,'upload/index.js'),(777,'index.js')]:txt(x,185,label,15,'#a5bac6',500,True)
for i,(label,r) in enumerate([('A · v7.0.2 / v7.0.1',records[0]),('B · v5.0.0',records[2]),('C · v4.2.0',records[3])]):
    y=203+51*i
    txt(57,y+22,label,17,'#e5f2f7',650)
    for x,(key,val) in zip([302,452,602,777],axes):
        match=r['fields'][key]==val
        rect(x,y,82,35,'#1d4c50' if match else '#293747',7)
        txt(x+34,y+23,'1' if match else '0',17,'#80e5d3' if match else '#9bb2bd',700,True)
    result=['1.000 · exact','0.333 · related','0.000 · excluded'][i]
    txt(966,y+23,result,16,'#80e5d3' if i<2 else '#e7b773',650)
txt(57,360,'A stores one state vector with two distinct measurement receipts.',15,'#a5bac6')
txt(40,401,'Axis IDs are categorical, not distances. Similarity = shared known features / union of known features.',16,'#a5bac6')
a.append('</svg>')
(ROOT/'assets/lim-clusters.svg').write_text('\n'.join(a)+'\n')
s.close()
