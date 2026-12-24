"""Recompute all per-figure metrics and the frozen non-regression gate."""
from __future__ import annotations
import argparse,csv,json,statistics,sys
from pathlib import Path
from score import score
def read(p):return {r['id']:r for r in map(json.loads,p.read_text().splitlines())}
def main():
    p=argparse.ArgumentParser();p.add_argument('--manifest',type=Path,required=True)
    p.add_argument('--before',type=Path,required=True);p.add_argument('--after',type=Path,required=True)
    p.add_argument('--csv',type=Path);a=p.parse_args()
    before,after=read(a.before),read(a.after)
    cases={c['id']:c for c in json.loads(a.manifest.read_text())['cases']}
    assert before.keys()==after.keys()
    expected={i for i,c in cases.items() if c['split']==next(iter(before)).split('-',1)[0]}
    assert set(before)==expected
    rows=[]; errors=[]; old_wrong=new_wrong=0
    for id,b in before.items():
        n=after[id];c=cases[id]
        assert b['sha256']==n['sha256']==c['sha256']
        bm,nm=b['modules'],n['modules'];bs,ns=score(c,bm),score(c,nm)
        both=[('before',b,bs),('after',n,ns)]
        for variant,d,s in both:
            rows.append({'id':id,'variant':variant,'ms':d['ms'],**{k:v for k,v in s.items() if isinstance(v,int)}})
        def fail(condition,name):
            if not condition:errors.append(f'{id}: {name}')
        for k in ('ocr','colors','structure'):
            fail(bm[k]==nm[k],f'{k} changed')
        br,nr=bm['regions']['data'],nm['regions']['data']
        keys=('baseline_groups','left_edge_groups')
        fail({k:v for k,v in br.items() if k not in keys}=={k:v for k,v in nr.items() if k not in keys},'regions changed outside groups')
        for k in keys:fail(all(g in br[k] for g in nr[k]),'invented or modified group')
        def supp(s):return {(g['orientation'],tuple(g['matched'])) for g in s['groups'] if g['status']=='supported'}
        def labels(s):return {(l['bar_id'],l['label']) for l in s['category_details'] if l['group_status']=='supported' and l['status']=='match'}
        fail(supp(bs)<=supp(ns),'supported group lost')
        fail(labels(bs)<=labels(ns),'supported category association lost')
        fail(bs['matched_bars']==ns['matched_bars'],'matched rectangle IDs changed')
        for k in ('groups_wrong_span','groups_unresolved','category_nonmatch'):
            fail(ns[k]<=bs[k],f'{k} increased')
        fail(ns['rank_correct_pairs']>=bs['rank_correct_pairs'],'correct relative rank lost')
        def ordinary_links(m):return (m.get('layout',{}).get('data') or {}).get('links',[])
        fail(ordinary_links(bm)==ordinary_links(nm),'ordinary layout links changed')
        if c['family']=='blank':fail(ns['ocr_words']==0 and not ns['groups'],'blank claim')
        old_wrong+=bs['groups_wrong_span'];new_wrong+=ns['groups_wrong_span']
    if new_wrong>=old_wrong:errors.append('no reduction in contradicted span claims')
    if a.csv:
        with a.csv.open('w') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    for variant in ('before','after'):
        part=[r for r in rows if r['variant']==variant]; cols=[k for k in part[0] if k not in ('id','variant','ms')]
        print(variant,{k:sum(r[k] for r in part) for k in cols},'median ms',statistics.median(r['ms'] for r in part))
    print('GEOMETRY GATE', 'PASS' if not errors else 'REJECT', errors)
    return bool(errors)
if __name__=='__main__':sys.exit(main())
