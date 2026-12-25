"""Compare frozen actual extraction receipts without changing the gate."""
import gzip,json,statistics,sys
from pathlib import Path
root=Path(sys.argv[1])
def receipts(name):
    plain=root/(name+'.jsonl')
    fh=plain.open() if plain.exists() else gzip.open(root/(name+'.jsonl.gz'),'rt')
    with fh:
        return {i['id']:i['results'] for i in map(json.loads,fh)}
M=json.load(open(root/'manifest.json'));B=receipts('baseline');C=receipts('candidate')
def vis(r):return {k:v for k,v in r['modules'].items() if k!='exif'}
def diff(a,b):
    x,y=vis(a),vis(b);return sorted(k for k in x.keys()|y.keys() if x.get(k)!=y.get(k))
def family(n):
    if n in ('mars','fermi'): return 'NASA'
    if n.startswith(('calculator','texteditor','fontviewer')): return 'GNOME'
    if n.startswith('leaflet'): return 'Leaflet'
    return n
rows=[]
assert set(B)==set(C)=={r['id'] for r in M}
for m in M:
    n=m['id'];b=B[n];c=C[n];s=c['source'];r=c['reference']
    assert s['canonical_rgb']==r['canonical_rgb'],n
    assert vis(s)==vis(r),n
    assert s['modules']['exif']==b['source']['modules']['exif'],n
    if m['mutant']:
        assert c['mutant']['canonical_rgb']==r['canonical_rgb'],n
        assert vis(c['mutant'])==vis(r),n
        assert c['mutant']['view']==s['view'],n
    nonopaque=sum(m['alpha'][:2])>0
    if not nonopaque:
        assert s['view'] is None,n
        assert s['json']==b['source']['json'] and s['text']==b['source']['text'],n
    else:
        assert s['view']==dict(alpha_composite='#ffffff',alpha_zero_pixels=m['alpha'][0],
            alpha_partial_pixels=m['alpha'][1],alpha_opaque_pixels=m['alpha'][2]),n
    rows.append(dict(id=n,kind=m['kind'],family=family(n),nonopaque=nonopaque,baseline_differences=diff(b['source'],b['reference']),baseline_mutant_differences=diff(b['mutant'],b['reference']) if 'mutant' in b else None,candidate_differences=diff(s,r),candidate_mutant_differences=diff(c['mutant'],r) if 'mutant' in c else None,baseline_seconds=b['source']['seconds'],candidate_seconds=s['seconds']))
real=[r for r in rows if r['kind']=='native' and r['nonopaque']]
wrong=[r for r in real if r['baseline_differences']]
groups={r['family'] for r in wrong}
strongest=max(groups,key=lambda x:sum(r['family']==x for r in wrong))
outside=[r for r in wrong if r['family']!=strongest]
assert len(wrong)/len(real)>=.3 and len(groups)>=4 and outside
for backend in ['opencv','zxing']:
    def code(i,role):
        r=C[i][role];return r['codes'] if backend=='opencv' else r['zxing']['codes']
    assert all(code('control-hidden',role)['count']==0 for role in ('source','reference','mutant'))
    assert code('control-visible','source')['codes']==[{'type':'QR','value':'HIDDEN-ALPHA-13579'}]
for role in ('source','reference','mutant'):
    assert C['control-hidden'][role]['ocr']['text']=='VISIBLE 2468'
assert 'HIDDEN 13579' in C['control-visible']['source']['ocr']['text']
result=dict(rows=rows,native_nonopaque=len(real),native_baseline_mismatches=len(wrong),families=sorted(groups),strongest_family=strongest,baseline_mismatches_outside_strongest=len(outside),native_candidate_mismatches=0,opaque_exact=sum(not r['nonopaque'] for r in rows),mutants=sum(r['baseline_mutant_differences'] is not None for r in rows),median_observed_baseline_seconds=statistics.median(x['source']['seconds'] for x in B.values()),median_observed_candidate_seconds=statistics.median(x['source']['seconds'] for x in C.values()))
print(json.dumps(result,indent=2))
