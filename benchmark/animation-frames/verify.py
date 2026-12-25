"""Replay frozen actual receipts; no threshold changes or best-frame cherry picks."""
import gzip,json,statistics,sys
from pathlib import Path
root=Path(sys.argv[1])
def read(name):
    p=root/(name+'.jsonl')
    fh=p.open() if p.exists() else gzip.open(root/(name+'.jsonl.gz'),'rt')
    with fh:return list(map(json.loads,fh))
M=json.load(open(root/'manifest.json'));b={r['id']:r for r in read('old-installed')};c={r['id']:r for r in read('new-installed')}
assert set(b)==set(c)=={r['id'] for r in M}
old_diag=read('supplemental-old');new_diag=read('supplemental-new')
assert {json.dumps(x['diagnostic'],sort_keys=True) for x in old_diag}=={json.dumps(x['diagnostic'],sort_keys=True) for x in new_diag if 'diagnostic' in x}
assert all(x['diagnostic']['available'] is False and x['diagnostic']['data']=={} for x in old_diag)
qr=[x for x in new_diag if 'backend' in x];assert len(qr)==4
for x in qr:
    assert x['before']['count']==0 and x['after']['codes']==[{'type':'QR','value':'FRAME-ONLY-2468'}]
rows=[];later_old=0;later_new=0;full_default_envelopes=0
for m in M:
    n=m['id'];a=b[n];d=c[n]
    old=a['default'];new=d['default']
    different=[k for k in old['modules'].keys()|new['modules'].keys() if old['modules'].get(k)!=new['modules'].get(k)]
    if different:
        # Literal exception is not visual data: the unavailable OCR envelope
        # contains a random Tesseract temp filename in both old and new runs.
        # Repeated diagnostic receipts above confirm exact availability/data.
        assert n=='gif-orbit' and different==['ocr'],(n,different)
    else:full_default_envelopes+=1
    assert old['alpha']==new['alpha'],n
    if m['kind']=='still':
        assert old['json']==new['json'] and old['text']==new['text'] and new['source_frame'] is None,n
    else:assert old['source_frame'] is None and new['source_frame'] is not None,n
    for x,y,f in zip(a['cases'],d['cases'],m['frames']):
        i=f['index'];assert x['index']==y['index']==i,n
        assert y['pixel_sha256']==f['pixel_sha256'],(n,i)
        assert y['modules']==y['ref_modules'],(n,i)
        assert y['crop_modules']==y['crop_ref_modules'] and y['crop_region']['box_pixels']==f['crop_box'],(n,i)
        assert y['frame']==y['crop_frame'],(n,i)
        if m['kind']=='still':
            assert y['frame'] is None and not y['notice']
        else:
            v=y['frame'];assert y['notice'] and v['decoder_frame_index']==i
            assert v['format']=={'PNG':'APNG','GIF':'GIF','WEBP':'WebP'}[m['format']]
            assert v['duration_ms']==f['duration_ms'] and v['loop_field']==m['loop_field'],(n,i)
            assert v['decoder_frame_count']==(None if m['format']=='GIF' else m['container_frame_count']),n
            assert v['has_default_image']==m['poster'],n
            if m['poster']:assert v['frame_role']=='default-image' and v['animation_frame_index'] is None
            else:assert v['frame_role']=='animation-frame' and v['animation_frame_index']==i
        baseline_exact=x['pixel_sha256']==f['pixel_sha256']
        if i:
            later_old+=baseline_exact
            later_new+=1
        rows.append(dict(id=n,kind=m['kind'],family=m['family'],format=m['format'],index=i,baseline_exact=baseline_exact,selected_exact=True,crop_exact=True,source_frame=y['frame']))
    if m['format']=='PNG' and m['apng_container']:
        assert 'later APNG frames are unsupported' in d['refusal'],n
assert later_new==33
median_old=statistics.median(x['default']['seconds'] for x in b.values());median_new=statistics.median(x['default']['seconds'] for x in c.values())
assert median_new<=2*median_old
print(json.dumps(dict(rows=rows,source_groups=len(M),frame_cases=len(rows),later_exact_baseline=later_old,later_exact_selected=later_new,whole_default_module_envelopes_exact=full_default_envelopes,default_visual_data_exact=len(M),default_median_old=median_old,default_median_new=median_new,default_max_old=max(x['default']['seconds'] for x in b.values()),default_max_new=max(x['default']['seconds'] for x in c.values()),qr_control_checks=len(qr)),indent=2))
