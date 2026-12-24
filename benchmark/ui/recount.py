"""Recount the committed observations without Chromium, OCR or Blindsight."""
from __future__ import annotations
import argparse
import csv
import json
from pathlib import Path
import statistics
from measure import score

ROOT=Path(__file__).resolve().parent
VARIANTS=('main','before','candidate')
SPLITS=('dev','confirm')

def recount():
    manifest=json.loads((ROOT/'manifest.json').read_text())
    cases={c['id']:c for c in manifest['cases']}
    rows=[]
    observed={}
    for split in SPLITS:
        for variant in VARIANTS:
            path=ROOT/'observations'/f'{split}-{variant}.jsonl'
            records=[json.loads(line) for line in path.read_text().splitlines()]
            assert [r['id'] for r in records]==[c['id'] for c in manifest['cases'] if c['split']==split]
            for r in records:
                c=cases[r['id']]
                assert r['sha256']==c['sha256']
                metrics=score(c,r['modules'])
                row={'split':split,'variant':variant,'id':r['id'],'kind':c['kind'],'theme':c['theme'],
                     'width':c['width'],'height':c['height'],'font_size':c['font_size'],'ms':r['ms'],
                     **{k:v for k,v in metrics.items() if isinstance(v,int)}}
                rows.append(row)
                observed[(variant,r['id'])]=(r['modules'],metrics)
    for c in manifest['cases']:
        if c['split']!='confirm':continue
        old,m0=observed['before',c['id']]
        new,m1=observed['candidate',c['id']]
        for m in ('ocr','regions','colors','structure'):
            assert old[m]==new[m],(c['id'],m)
        assert m1['links_exact']>=m0['links_exact'] and m1['links_wrong']<=m0['links_wrong'],c['id']
        if c['kind']=='empty':
            assert m1['words_unmatched']==m1['links_total']==0,c['id']
    return rows,observed

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--csv',type=Path,help='Write the per-image CSV (optional)')
    args=p.parse_args()
    rows,obs=recount()
    keys=[k for k in rows[0] if k not in ('id','split','variant','kind','theme','width','height','font_size','ms')]
    for split in SPLITS:
        for variant in VARIANTS:
            rs=[r for r in rows if r['split']==split and r['variant']==variant]
            print(split,variant,*(f'{k}={sum(r[k] for r in rs)}' for k in keys),
                  'median_ms='+str(round(statistics.median(r['ms'] for r in rs),2)))
    print('Strict confirmation gate passed; rejected anyway (coverage tradeoff; see README).')
    if args.csv:
        with args.csv.open('w') as f:
            writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
if __name__=='__main__':main()
