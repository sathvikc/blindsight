"""Score the frozen gate, including module equivalence and default parity."""
from pathlib import Path
import gzip,json,statistics,sys

root=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).parent
def read(path):
    opener=gzip.open if path.suffix=='.gz' else open
    with opener(path,'rt') as f:return {r['id']:r for r in map(json.loads,f)}
def path(name):
    p=root/(name+'.jsonl.gz')
    return p if p.exists() else root/(name+'.jsonl')
m={r['id']:r for r in json.loads((root/'manifest.json').read_text())}
b=read(path('baseline'));c=read(path('candidate'))
assert m.keys()==b.keys()==c.keys()
cases=[];real=[]
for id,x in m.items():
    old,new=b[id],c[id];errors=[]
    if x['kind']=='reject':
        assert isinstance(new['refused'],str) and isinstance(new['crop_refused'],str),id
        cases.append(dict(id=id,refused=True));continue
    d,cr=new['descriptor'],new['crop']
    for what,actual,expected in [
        ('full pixels',new['pixel_sha256'],x['display_sha256']),
        ('crop pixels',new['crop_sha256'],x['crop_sha256']),
        ('size',[d['width'],d['height']],x['display_size']),
        ('crop box',cr['region']['box_pixels'],x['crop_box']),
        ('crop source size',[cr['region']['original_width'],cr['region']['original_height']],x['display_size']),
        ('crop frame',cr['region']['coordinate_frame'],'crop-local-display'),
        ('decoded size',d['source_orientation']['decoded_size'],old['descriptor']['source_orientation']['decoded_size'] if 'source_orientation' in old['descriptor'] else x['encoded_size']),
        ('analyzed size',d['source_orientation']['analyzed_size'],x['display_size']),
        ('encoded size',d['source_orientation']['encoded_size'],x['encoded_size']),
        ('code',d['source_orientation']['code'],x['code']),
        ('frame',d['source_orientation']['coordinate_frame'],'display-image-normalized'),
        ('crop source notice',cr['source_orientation'],d['source_orientation']),
        ('source metadata',d['modules']['exif'],old['descriptor']['modules']['exif']),
        ('crop metadata',cr['modules']['exif']['data'],{'present':False}),
        ('native',new['default'],old['descriptor']),
        ('native crop',new['default_crop'],old['crop']),
        ('native crop pixels',new['default_crop_sha256'],old['crop_sha256']),
    ]:
        if actual!=expected:errors.append(what)
    applied='none' if x['code'] in (None,1) else 'tiff-decoder' if x['category']=='TIFF' else 'blindsight'
    if d['source_orientation']['applied_by']!=applied or d['source_orientation']['exif_applied']!=(applied!='none'):errors.append('applied')
    counts=x['alpha_counts']
    expected_view=None
    if counts and (counts[0] or counts[1]):
        expected_view=dict(alpha_composite='#ffffff',alpha_zero_pixels=counts[0],alpha_partial_pixels=counts[1],alpha_opaque_pixels=counts[2])
    if d.get('image_view')!=expected_view:errors.append('alpha')
    for prefix,expected,actual in [('full',new['reference']['modules'],d['modules']),('crop',new['crop_reference']['modules'],cr['modules'])]:
        for k,v in expected.items():
            if actual.get(k)!=v:errors.append(f'{prefix} {k}')
        if set(actual)-{'exif'}!=set(expected):errors.append(f'{prefix} module names')
    row=dict(id=id,category=x['category'],kind=x['kind'],
             baseline_full=old['pixel_sha256']==x['display_sha256'],
             baseline_crop=old['crop_sha256']==x['crop_sha256'],candidate_full=not errors,
             full_modules=len(new['reference']['modules']),crop_modules=len(new['crop_reference']['modules']),
             old_seconds=old['seconds'],new_seconds=new['seconds'],errors=errors)
    cases.append(row)
    if x['kind']=='real':real.append(row)
assert all(r.get('refused',False) or not r['errors'] for r in cases),[r for r in cases if r.get('errors')]
assert sum(not r['baseline_full'] and not r['baseline_crop'] for r in real)>=5
old_median=statistics.median(r['old_seconds'] for r in real);new_median=statistics.median(r['new_seconds'] for r in real)
assert new_median<=2*old_median
print(json.dumps(dict(valid=len(cases)-sum(r.get('refused',False) for r in cases),
    refused=sum(r.get('refused',False) for r in cases),real_baseline_full=sum(r['baseline_full'] for r in real),
    real_baseline_crop=sum(r['baseline_crop'] for r in real),old_median=old_median,new_median=new_median,cases=cases),indent=2))
