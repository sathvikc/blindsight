"""Replay frozen exact pixels and existing descriptors/crop on selected pages."""
import hashlib,json,sys,tempfile
from pathlib import Path
from time import perf_counter
import resource
from PIL import Image
import numpy as np
import tifffile
from blindsight import extract
from blindsight.context import load_context
from blindsight.mcp_server import _extract_from_source

HERE=Path(__file__).resolve().parent
original,refs,controls,out=map(Path,sys.argv[1:])
sha=lambda b:hashlib.sha256(b).hexdigest()
modules=['colors','regions','indexed_color']
rows=[]
def module_data(d):
    return {k:(d.get(k).available,d.get(k).data) for k in modules}
def rgb(im):
    if 'A' in im.getbands():
        result=Image.new('RGB',im.size,'white')
        result.paste(im,mask=im.getchannel('A'));return result
    return im.convert('RGB')
def measured(source,index,truth,expected,ref_path,kind,ocr=False):
    start=perf_counter()
    ctx=load_context(source,composite_alpha=True,page_index=index)
    observed=sha(ctx.visual_pil.tobytes())
    seconds=perf_counter()-start
    assert observed==expected and list(ctx.visual_pil.size)==truth, (source,index,observed,expected)
    assert ctx.source_page['ifd_index']==index and ctx.source_frame is None
    # Independent plain Pillow select+static conversion alternative.
    start=perf_counter()
    with Image.open(source) as im:
        im.seek(index);plain=rgb(im)
    baseline_time=perf_counter()-start
    baseline_hash=sha(plain.tobytes())
    del plain
    chosen=modules+(['ocr'] if ocr else [])
    start=perf_counter()
    d=extract(str(source),modules=chosen,page_index=index)
    descriptor_time=perf_counter()-start
    static=extract(str(ref_path),modules=chosen)
    assert module_data(d)==module_data(static),(source,index)
    if ocr:
        assert (d.get('ocr').available,d.get('ocr').data)==(static.get('ocr').available,static.get('ocr').data),(source,index,'ocr')
    with tempfile.TemporaryDirectory() as tmp:
        crop=[.2,.18,.8,.74]
        c=_extract_from_source(str(source),modules=modules,page_index=index,crop=tuple(crop))
        w,h=truth;box=[round(v*u) for v,u in zip(crop,[w,h,w,h])]
        assert c.region['box_pixels']==box and c.region['page_index']==index and c.region['coordinate_frame']=='crop-local-tiff-page'
        cropped=Path(tmp)/'crop.png'
        with Image.open(ref_path) as im:im.crop(box).save(cropped)
        assert module_data(c)==module_data(extract(str(cropped),modules=modules)),(source,index,'crop')
    row=dict(kind=kind,file=source.name,index=index,size=truth,scope=ctx.source_page,source_orientation=ctx.source_orientation,
             rgb_sha256=observed,plain_pillow_sha256=baseline_hash,exact_pixel=True,plain_exact=baseline_hash==expected,
             full_modules_exact=True,crop_modules_exact=True,crop_pixels=box,
             selected_context_seconds=round(seconds,6),plain_pillow_decode_seconds=round(baseline_time,6),
             selected_descriptor_seconds=round(descriptor_time,6))
    if ocr:
        text=d.get('ocr')
        row.update(ocr_exact=True,ocr_available=text.available,ocr_word_count=text.data.get('word_count'),ocr_confidence=text.data.get('confidence'))
    rows.append(row)
    print(kind,source.name,index,'exact',observed[:12], 'plain',row['plain_exact'],flush=True)

for r in json.loads((HERE/'real-frozen.json').read_text()):
    source=original/(r['id']+'.tif')
    s=next(s for s in json.loads((HERE/'sources.json').read_text()) if s['id']==r['id'])
    assert sha(source.read_bytes())==s['sha256']
    ref=refs/f"{r['id']}-{r['index']}.png"
    with Image.open(ref) as im:assert sha(im.tobytes())==r['reference_rgb_sha256']
    measured(source,r['index'],r['size'],r['reference_rgb_sha256'],ref,'published' if r['id']!='sample' else 'generated-sample',
             ocr=(r['id'],r['index']) in {('arene',50),('chevalier',40),('sample',1)})

def orient(a,v):
    return {1:lambda x:x,2:lambda x:x[:,::-1],3:lambda x:x[::-1,::-1],4:lambda x:x[::-1],
            5:lambda x:x.transpose(1,0,2),6:lambda x:np.rot90(x,-1),7:lambda x:x.transpose(1,0,2)[::-1,::-1],8:lambda x:np.rot90(x,1)}[v](a)
for r in json.loads((HERE/'controls-frozen.json').read_text()):
    p=controls/r['file']
    assert sha(p.read_bytes())==r['file_sha256']
    if 'negative' in r:
        try:load_context(p,composite_alpha=True,page_index=r['index'])
        except Exception as e:rows.append(dict(kind='negative',file=p.name,index=r['index'],reason=str(e),refused=True));continue
        raise AssertionError(r)
    # Tifffile independently decodes raw or Deflate source sample arrays.
    with tifffile.TiffFile(p) as t:a=t.pages[r['index']].asarray()
    if a.ndim==2:a=np.repeat(a[:,:,None],3,axis=2)
    elif a.shape[2]==4:
        alpha=a[:,:,3:4].astype('uint32')
        a=((a[:,:,:3].astype('uint32')*alpha+255*(255-alpha)+127)//255).astype('uint8')
    a=orient(a,r['orientation'])
    assert sha(a.tobytes())==r['rgb_sha256']
    with tempfile.TemporaryDirectory() as tmp:
        ref=Path(tmp)/'literal.png';Image.fromarray(a).save(ref)
        measured(p,r['index'],r['size'],r['rgb_sha256'],ref,'literal')
for s in json.loads((HERE/'sources.json').read_text()):
    if not s.get('negative'):continue
    p=original/(s['id']+'.tif')
    assert sha(p.read_bytes())==s['sha256']
    try:load_context(p,composite_alpha=True,page_index=0)
    except Exception as e:rows.append(dict(kind='negative',file=p.name,index=0,reason=str(e),refused=True));continue
    raise AssertionError(s)
out.write_text(json.dumps({"rows":rows,"process_peak_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss},indent=2)+'\n')
