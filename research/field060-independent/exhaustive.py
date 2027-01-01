"""Independent controlled omission audit, not a live field trial.
Run from a LIM v0.6 checkout with PYTHONPATH=. python <this file>.
"""
from collections import Counter
from itertools import product
import json
from pathlib import Path
from eai_lim.crosscheck import SCHEMA, check
from eai_lim.observe import SCHEMA as OBS, seal
from project_config import hash_json


def route(values, contract):
    p = dict(schema=SCHEMA, run='audit', contract_sha256=hash_json(contract),
             sources={'a': dict(collector='a',role='action',origin='a'),
                      'b': dict(collector='b',role='display',origin='ui'),
                      'c': dict(collector='c',role='display',origin='ui')})
    channels = {}
    for key, seq in zip('abc',values,strict=True):
        s = dict(schema=OBS,id=contract['id'],run='audit/'+key,complete=True,
                 events=[dict(seq=i,kind='selection',state=x) for i,x in enumerate(seq,1)])
        channels[key] = dict(stream=s,receipt=seal(s))
    return check(contract,p,channels)['route']


def score(contract, pairs):
    groups={k:Counter() for k in ('one_display','both_displays','action','all')}
    for seq,part,expected in pairs:
        for k,values in [('one_display',(seq,part,seq)),('both_displays',(seq,part,part)),
                         ('action',(part,seq,seq)),('all',(part,part,part))]:
            answer=route(values,contract)
            groups[k]['correct' if answer==expected else 'unknown' if answer=='unknown' else 'FP' if answer=='not_met' else 'FN']+=1
    return {k:dict(v) for k,v in groups.items()}


def run():
    expected='aba'
    contract=dict(schema='lim-route-v1',id='v1',steps=[dict(action='select',state=x) for x in expected])
    pairs=[]
    for n in range(2,6):
        for seq in map(''.join,product('abc',repeat=n)):
            for i in range(len(seq)):
                pairs.append((seq,seq[:i]+seq[i+1:],'met' if seq==expected else 'not_met'))
    result={'synthetic_exhaustive':score(contract,pairs),'derived_from_prior_field050':{}}
    readings=json.loads(Path('research/field050/readings.json').read_text())
    norm=lambda x:str(x).lower().split(' [')[0]
    for tool in ('activation','unit','size'):
        contract=json.loads(Path('research/field040',tool+'.json').read_text())
        pairs=[]
        for i in (0,2):
            seq=list(map(norm,readings[tool][i]));pairs.append((seq,seq[:1]+seq[2:],'met' if i==0 else 'not_met'))
        result['derived_from_prior_field050'][tool]=score(contract,pairs)
    return result

if __name__=='__main__':
    result=run()
    print(json.dumps(result,indent=2,sort_keys=True))
    assert result['synthetic_exhaustive']['one_display']=={'correct':1638}
    assert result['synthetic_exhaustive']['both_displays']=={'unknown':1638}
    assert result['synthetic_exhaustive']['action']=={'unknown':1638}
    assert result['synthetic_exhaustive']['all']=={'correct':1623,'FP':3,'FN':12}
