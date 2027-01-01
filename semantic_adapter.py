"""CLI and LIM2 bridge for verified, source-scoped semantic projections."""
import argparse
import json
import sys
from semantic_registry import (VERSION,CONCEPTS,CONTRACTS,map_fields,project_eaiwork,
                               project_action,project_panel,valid,resolve)
from longitudinal import digest
from lim_vector import VectorStore

def project(contract,payload,entity=None):
    if contract=="eaiwork-trace-v1":result=project_eaiwork(payload)
    elif contract=="github-action-metadata-v1":result=project_action(payload)
    elif contract=="teachable-machine-panel-v1":result=project_panel(payload)
    else:
        if entity is None:raise ValueError("reviewed flat source field context requires entity")
        result=map_fields(contract,entity,payload)
    result["source_sha256"]=digest(payload)
    return result


def index_projection(store,*,scope,observation_id,observed_at,projection):
    """Admit only typed registry output to a separate semantic search series.
    Do not use the legacy mission history role labels on this generic view.
    """
    contract=projection.get("contract")
    if contract not in CONTRACTS or projection.get("semantic_version")!=VERSION:
        raise ValueError("unknown semantic contract")
    fields=projection["fields"];expected=set()
    for receipt in projection["receipt"]:
        mapping=resolve(contract,receipt["path"],layer=receipt["layer"],kind=receipt["kind"])
        if mapping.get("concept")!=receipt["concept"]:raise ValueError("inconsistent mapping receipt")
        k=f'{receipt["layer"]}/{receipt["concept"]}/{receipt["entity"]}'
        if k not in fields or k in expected:raise ValueError("missing/ambiguous mapped field")
        if receipt["status"]=="mapped":
            if not valid(receipt["kind"],fields[k]):raise ValueError("mapped value incompatible")
        elif receipt["status"]!="unknown" or fields[k] is not None:raise ValueError("unapproved field")
        expected.add(k)
    if set(fields)!=expected:raise ValueError("unapproved projection field")
    return store.add_projection(scope=scope,method=VERSION+":"+contract,
        observation_id=observation_id,observed_at=observed_at,fields=fields,
        source_sha=projection["source_sha256"])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--contract",required=True)
    parser.add_argument("--entity")
    args=parser.parse_args()
    for line in sys.stdin:
        try:print(json.dumps(project(args.contract,json.loads(line),args.entity),sort_keys=True))
        except (ValueError,TypeError,KeyError,AttributeError) as e:
            print(json.dumps({"status":"unavailable","reason":str(e)}))

if __name__=="__main__":main()
