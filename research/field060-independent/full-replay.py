"""Score three external repeat captures; all omission variants are derived.
Run from checkout root: PYTHONPATH=. python research/field060-independent/full-replay.py.
"""
import json, random, re, subprocess, sys
from pathlib import Path
from collections import Counter, defaultdict
from eai_lim.crosscheck import SCHEMA, check
from eai_lim.observe import SCHEMA as OBS, inspect, seal
from project_config import hash_json
if sys.argv[1:]==['score']:
    for line in sys.stdin:
        c,p,s=json.loads(line)
        old=inspect(c,s['b']['stream'],s['b']['receipt'])
        print(json.dumps([old['route'],check(c,p,s)['route']]))
    sys.exit()
rng=random.Random(274601)
root=Path(__file__).parent
rows=[]
for tool in ('activation','unit','font'):
    file='size' if tool=='font' else tool
    plan=json.loads(Path('research/field040',file+'.json').read_text())
    raw=json.loads((root/(tool+'-readings.json')).read_text())
    codes={}
    def mask(value):
        key=str(value).lower().split(' [')[0]
        if key not in codes:codes[key]=str(rng.getrandbits(96))
        return codes[key]
    contract=dict(schema=plan['schema'],id=mask(plan['id']),steps=[dict(action='select',state=mask(s['state'])) for s in plan['steps']])
    policy=dict(schema=SCHEMA,run='audit',contract_sha256=hash_json(contract),sources={k:dict(collector=k,role='action' if k=='a' else 'display',origin='operation' if k=='a' else 'ui') for k in 'abc'})
    def make(channels,kinds=None):
        streams={}
        for k,seq in channels.items():
            mode=kinds.get(k) if kinds else None
            s=dict(schema=OBS,id=contract['id'],run='audit/'+k,complete=True,events=[dict(seq=j,kind=mode[j-1] if mode else 'selection',state=mask(x)) for j,x in enumerate(seq,1)])
            streams[k]=dict(stream=s,receipt=seal(s))
        return streams
    for case in raw['routes']:
        name=case['label'];ev=case['events']
        if tool!='font':
            full={k:[x[i].split('(selected) ')[-1] for x in ev] for i,k in enumerate('abc')}
        else:
            # Starting checkpoint is allowed. Later endpoints require actual focus-loss.
            assert all((i==0 and not x[2] and not x[5]) or (x[3] and not x[5]) for i,x in enumerate(ev))
            full={'a':[x[0] for x in ev],'b':[x[4] for x in ev],'c':[x[6] for x in ev]}
            assert [x[7] for x in ev]==full['c']
            # Preserve raw movements independently; never manufacture confirmations.
            rawmoves=[ev[0][4]]+[v for x in ev[1:] for v in x[2]]
            rk={'a':['selection']+['move']*(len(rawmoves)-1),'b':['selection']+['move']*(len(rawmoves)-1)}
            rawchannels={'a':rawmoves,'b':rawmoves,'c':full['c']}
            rows.append(('raw',tool,name,[contract,policy,make(rawchannels,rk)]))
            # Full actual action sequence including movement and explicit boundary.
            actions=[]; kinds=[]
            for i,x in enumerate(ev):
                actions.extend(x[2]);kinds.extend(['move']*len(x[2]))
                actions.append(x[4]); kinds.append('confirm' if x[3] else 'selection')
            channels=dict(full,a=actions)
            rows.append(('actual_actions',tool,name,[contract,policy,make(channels,{'a':kinds})]))
        def record(group,drop):
            channels={k:(seq[:1]+seq[2:] if k in drop else seq) for k,seq in full.items()}
            rows.append((group,tool,name,[contract,policy,make(channels)]))
        record('complete','')
        if name!='wrong':
            for group,drop in [('primary_only','b'),('both_displays','bc'),('action_only','a'),('all','abc')]:record(group,drop)
rng.shuffle(rows)
output=subprocess.check_output([sys.executable,__file__,'score'],input=''.join(json.dumps(x[3])+'\n' for x in rows),text=True)
counts=defaultdict(lambda:defaultdict(Counter))
for (group,tool,name,_),line in zip(rows,output.splitlines(),strict=True):
    for version,v in zip(('0.5','0.6'),json.loads(line),strict=True):
        label={'met':'TN','not_met':'FP'} if name=='normal' else {'met':'FN','not_met':'TP'}
        counts[group][version][label.get(v,'unknown')]+=1
print(json.dumps(counts,sort_keys=True,indent=2))
