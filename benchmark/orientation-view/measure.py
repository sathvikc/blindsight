"""Run the frozen orientation check through real extraction and region calls."""
import hashlib,json,sys,time
from pathlib import Path
import cv2
from blindsight import extract
from blindsight.context import load_context
from blindsight.mcp_server import _extract_from_source
from blindsight.modules import REGISTRY
cv2.setNumThreads(1)
root=Path(sys.argv[1]).resolve()
optional={'landscape-6','phone-stairs','jpeg-6','png-7','tiff-5'}
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
def mods(d):
    return {k:digest(v) for k,v in d['modules'].items() if k!='exif'}
def exif(d):
    v=d['modules'].get('exif',{}).get('data') or {}
    return {'present':v.get('present'),'orientation':v.get('orientation'),'other_metadata_hash':digest({k:v.get(k) for k in ['date','device','gps']})}
with Path(sys.argv[2]).open('w') as out:
    for row in json.loads((root/'manifest.json').read_text()):
        p=root/row['file'];n=row['id']
        opts={'modules':[m.NAME for m in REGISTRY]} if n in optional else {}
        t=time.monotonic();desc=extract(str(p),**opts);seconds=time.monotonic()-t
        d=desc.to_json()
        # Actual full-resolution canonical view, independent from working resize.
        ctx=load_context(str(p),composite_alpha=True)
        pixels=hashlib.sha256(ctx.visual_pil.convert('RGB').tobytes()).hexdigest()
        crop=_extract_from_source(str(p),modules=['stats','colors','exif'],crop=(.1,.2,.6,.8)).to_json()
        ref=extract(str(root/row['crop_reference']),modules=['stats','colors']).to_json()
        # Verify notice survives omitted EXIF and Stats.
        reduced=extract(str(p),modules=['colors'])
        v=d['modules']
        record=dict(id=n,seconds=round(seconds,5),frame_size=[d['width'],d['height']],pixel_hash=pixels,
                    modules=mods(d),exif=exif(d),source_orientation=d.get('source_orientation'),
                    image_view=d.get('image_view'),json_hash=digest(d),text_hash=hashlib.sha256(desc.to_text().encode()).hexdigest(),
                    crop=crop['region'],crop_size=[crop['width'],crop['height']],crop_modules=mods(crop),crop_reference_modules=mods(ref),
                    crop_orientation=crop.get('source_orientation'),reduced_orientation=reduced.to_json().get('source_orientation'),
                    reduced_notice='source orientation:' in reduced.to_text(),
                    ocr_word_count=(v.get('ocr',{}).get('data') or {}).get('word_count'),codes=(v.get('codes',{}).get('data') or {}).get('codes'))
        out.write(json.dumps(record,ensure_ascii=False)+'\n');out.flush()
        print(n, 'pixels',pixel_hash if False else pixels==row['frame_sha256'],'crop',mods(crop)==mods(ref),flush=True)
