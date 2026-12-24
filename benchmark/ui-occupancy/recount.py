"""Independently recount the frozen fresh corpus; no browser or OCR required."""
from __future__ import annotations
import csv,json,statistics
from pathlib import Path
from score import score
ROOT=Path(__file__).resolve().parent
def recount():
    cases=json.loads((ROOT/'manifest.json').read_text())['cases']
    before=[json.loads(l) for l in (ROOT/'confirm-before.jsonl').read_text().splitlines()]
    after=[json.loads(l) for l in (ROOT/'confirm-candidate.jsonl').read_text().splitlines()]
    assert len(before)==len(after)==len(cases)==16
    assert len({c['sha256'] for c in cases})==16
    rows=[]
    for c,b,a in zip(cases,before,after):
        assert b['id']==c['id']==a['id']
        assert b['sha256']==c['sha256']==a['sha256']
        s0,s1=score(c,b['modules']),score(c,a['modules'])
        assert all(b['modules'][k]==a['modules'][k] for k in ('ocr','regions','colors','structure'))
        assert set(s0['correct_label_ids'])<=set(s1['correct_label_ids'])
        assert s1['wrong_links']<=s0['wrong_links']
        if c['kind']=='empty':
            assert s1['total_links']==0 and not a['modules']['ocr']['data']['word_boxes']
        suppressed=[x for x in s0['classifications'] if x['link'] not in [y['link'] for y in s1['classifications']]]
        assert all(x['class'].startswith('wrong') for x in suppressed),suppressed
        for variant,r,s in [('before',b,s0),('candidate',a,s1)]:
            rows.append({'id':c['id'],'family':c['kind'],'theme':c['theme'],'width':c['width'],'height':c['height'],'variant':variant,'ms':r['ms'],**{k:v for k,v in s.items() if isinstance(v,int)}})
        if suppressed:print(c['id'],[(x['link']['text'],x['class']) for x in suppressed])
    for variant in ('before','candidate'):
        rs=[r for r in rows if r['variant']==variant]
        keys=[k for k,v in rs[0].items() if isinstance(v,int) and k not in ('width','height')]
        print(variant,{k:sum(r[k] for r in rs) for k in keys},'median_ms',statistics.median(r['ms'] for r in rs))
    assert sum(r['wrong_links'] for r in rows if r['variant']=='candidate')<sum(r['wrong_links'] for r in rows if r['variant']=='before')
    return rows
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--csv',type=Path);a=p.parse_args()
    rows=recount()
    if a.csv:
        with a.csv.open('w') as f:
            writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    print('Frozen confirmation gate passed; inspect visual findings in README.')
