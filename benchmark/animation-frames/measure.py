"""Actual fixed default/selected frame outputs against frozen external pixels."""
import hashlib,json,sys,time
from pathlib import Path
import cv2
from blindsight import extract
from blindsight.context import load_context
from blindsight.mcp_server import _extract_from_source

cv2.setNumThreads(1)
root=Path(sys.argv[1]).resolve();candidate=sys.argv[3]=='candidate'
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
def modules(d):return {k:digest(v) for k,v in d.to_json()['modules'].items() if k!='exif'}
def focus(n):return ['stats','colors','regions','codes','ocr'] if n in ('gif-document','webp-document') else ['stats','colors','regions','codes']
with Path(sys.argv[2]).open('w') as out:
    for r in json.loads((root/'manifest.json').read_text()):
        n=r['id'];p=root/r['file'];t=time.monotonic();default=extract(str(p));elapsed=time.monotonic()-t
        base=dict(modules=modules(default),json=digest(default.to_json()),text=hashlib.sha256(default.to_text().encode()).hexdigest(),
                  alpha=default.image_view,source_frame=default.to_json().get('source_frame'),seconds=round(elapsed,5))
        cases=[]
        for f in r['frames']:
            i=f['index'];args={'frame_index':i} if candidate else {}
            ctx=load_context(str(p),composite_alpha=True,**args)
            pixel=hashlib.sha256(ctx.visual_pil.convert('RGB').tobytes()).hexdigest()
            selected=extract(str(p),modules=focus(n),**args)
            ref=extract(str(root/f['reference']),modules=focus(n))
            crop=_extract_from_source(str(p),modules=['stats','colors'],crop=(.1,.2,.6,.8),**args)
            cropref=extract(str(root/f['crop_reference']),modules=['stats','colors'])
            cases.append(dict(index=i,pixel_sha256=pixel,modules=modules(selected),ref_modules=modules(ref),crop_modules=modules(crop),crop_ref_modules=modules(cropref),crop_region=crop.region,
                  frame=selected.to_json().get('source_frame'),crop_frame=crop.to_json().get('source_frame'),notice='source frame:' in selected.to_text(),
                  codes=(selected.get('codes').data or {}).get('codes'),ocr=(selected.get('ocr').data or {}).get('text') if selected.get('ocr') else None))
        refusal=None
        if candidate and r['format']=='PNG':
            try:extract(str(p),modules=['stats'],frame_index=1)
            except ValueError as e:refusal=str(e)
        out.write(json.dumps(dict(id=n,default=base,cases=cases,refusal=refusal),ensure_ascii=False)+'\n');out.flush()
        print(n,'selected',sum(c['pixel_sha256']==f['pixel_sha256'] for c,f in zip(cases,r['frames'])),'/',len(cases),flush=True)
