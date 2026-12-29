"""Score the frozen caller policy against the independent authored source oracle."""
import json
from pathlib import Path
D=Path(__file__).resolve().parent

def good(p,q,dims):
    w,h=dims
    ix=max(0,min(p[2],q[2])-max(p[0],q[0]));iy=max(0,min(p[3],q[3])-max(p[1],q[1]))
    a=(p[2]-p[0])*(p[3]-p[1]);b=(q[2]-q[0])*(q[3]-q[1]);iou=ix*iy/(a+b-ix*iy)
    return iou>=.4 and p[2]-p[0]<=1.5*(q[2]-q[0]) and all(q[i]-2/[w,h][i]<=(p[i]+p[i+2])/2<=q[i+2]+2/[w,h][i] for i in range(2))

def score(name):
    oracle=json.loads((D/('holdout' if name=='holdout' else '')/'frozen.json').read_text())['cases']
    candidate=json.loads((D/f'candidate-{name}.json').read_text())['cases']
    rows=[]
    for case,queries in candidate.items():
        for query,receipt in queries.items():
            expected=oracle[case]['queries'][query];dims=oracle[case]['dimensions'];seen=set()
            for match in receipt['result']['matches']:
                if match['status']!='located':continue
                hit=next((i for i,q in enumerate(expected) if i not in seen and good(match['bbox'],q,dims)),None)
                if hit is not None:seen.add(hit)
                rows.append({'case':case,'query':query,'line':match['line'],'authored_oracle_match':hit is not None,
                             'gap_ratio':match['gap_ratio'],'gap_policy':match['gap_policy']})
    return {'rows':rows,'oracle_matched':sum(r['authored_oracle_match'] for r in rows),
            'oracle_matched_within_limit':sum(r['authored_oracle_match'] and r['gap_policy']=='within_limit' for r in rows),
            'unverified':sum(not r['authored_oracle_match'] for r in rows),
            'unverified_exceeds_limit':sum(not r['authored_oracle_match'] and r['gap_policy']=='exceeds_limit' for r in rows)}

if __name__=='__main__':
    result={name:score(name) for name in ('development','holdout')}
    (D/'policy.json').write_text(json.dumps(result,separators=(',',':'))+'\n')
    for name,r in result.items():print(name,{k:v for k,v in r.items() if k!='rows'})
