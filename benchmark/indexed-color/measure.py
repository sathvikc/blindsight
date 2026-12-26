"""Measure exact previous research payload parity and original-file view differences."""
from __future__ import annotations

import hashlib,importlib.util,io,json,resource,sys,time
from pathlib import Path
from statistics import median

import fitz,numpy as np
from PIL import Image
from blindsight import extract
from blindsight.context import load_context
from blindsight.modules import indexed_color

HERE=Path(__file__).resolve().parent
raw,research,fixture,out=map(Path,sys.argv[1:5]);fixture.mkdir(parents=True,exist_ok=True)
manifest=json.loads((HERE/'manifest.json').read_text())
sha=lambda b:hashlib.sha256(b).hexdigest()

def load(name,expected):
    path=research/(name+'.py');assert sha(path.read_bytes())==expected
    spec=importlib.util.spec_from_file_location('research_'+name,path)
    module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=module;spec.loader.exec_module(module)
    return module
rep=load('represent',manifest['original_encoder_sha256'])
norm=load('prepare',manifest['original_normalizer_sha256'])

def body(data):return "\n".join(indexed_color.render(data))
def decode(data):
    pal={p['code']:tuple(bytes.fromhex(p['hex'][1:])) for p in data['palette']}
    return np.asarray([[pal[c] for c in row] for row in data['grid']],dtype=np.int16)
rows=[]
for c in manifest['cases']:
    s=c['source'];k=s['id'];p=raw/s['file']
    data=p.read_bytes();assert sha(data)==s['source_sha256']
    rasterized=False
    if p.suffix=='.svg':
        with fitz.open(stream=data,filetype='svg') as d:
            page=d[0];pix=page.get_pixmap(matrix=fitz.Matrix(960/page.rect.width,960/page.rect.width),alpha=False)
            im=Image.frombytes('RGB',(pix.width,pix.height),pix.samples)
        canonical=norm.canonical(im)
        original_path=fixture/(k+'-rasterized.png');im.save(original_path)
        rasterized=True
    else:
        with Image.open(io.BytesIO(data)) as im:
            assert list(im.size)==s['encoded_size'];canonical=norm.canonical(im)
        original_path=p
    target=fixture/(k+'.png');canonical.save(target,format='PNG',compress_level=6)
    assert sha(target.read_bytes())==c['canonical']['png_sha256']
    assert sha(canonical.tobytes())==c['canonical']['rgb_sha256']
    prior,_=rep.palette_grid(canonical);expected=prior.text()
    assert sha(expected.encode('ascii'))==c['palette_payload']['body_sha256']
    obs=extract(str(target),modules=['indexed_color']).get('indexed_color')
    assert obs.available,obs.note
    actual=body(obs.data);assert actual==expected,k
    ref_grid=decode(obs.data)
    result={'id':k,'stratum':s['stratum'],'rasterized_source':rasterized,
            'canonical_png_sha256':sha(target.read_bytes()),'canonical_body_sha256':sha(actual.encode('ascii')),
            'canonical_body_bytes':len(actual.encode('ascii')),'canonical_grid_size':[obs.data['width'],obs.data['height']],
            'canonical_exact_judged_payload':True,'canonical_data_compact_bytes':len(json.dumps(obs.data,separators=(',',':'),ensure_ascii=True).encode('ascii'))}
    try:
        t=time.perf_counter();dsc=extract(str(original_path),modules=['indexed_color'],coordinate_frame='display');elapsed=(time.perf_counter()-t)*1000
        r=dsc.get('indexed_color');assert r.available,r.note
        rawbody=body(r.data);a=decode(r.data)
        ctx=load_context(str(original_path),composite_alpha=True,coordinate_frame='display')
        try:
            start_size=[ctx.rgb.shape[1],ctx.rgb.shape[0]]
            times=[]
            for i in range(10):
                t=time.perf_counter();z=indexed_color.run(ctx);times.append((time.perf_counter()-t)*1000);assert z==r.data
        finally:ctx.pil.close()
        result.update(original_size=[dsc.width,dsc.height],original_working_size=start_size,original_sample_size=r.data['sample_size'],
                      original_grid_size=[r.data['width'],r.data['height']],original_body_bytes=len(rawbody.encode('ascii')),
                      original_data_compact_bytes=len(json.dumps(r.data,separators=(',',':'),ensure_ascii=True).encode('ascii')),
                      original_body_sha256=sha(rawbody.encode('ascii')),original_exact_judged_payload=rawbody==expected,
                      original_grid_rgb_mae_vs_research=float(np.abs(a-ref_grid).mean()) if a.shape==ref_grid.shape else None,
                      full_original_extract_ms=elapsed,module_only_median_ms=median(times))
    except (ValueError,OSError) as exc:result.update(original_refused=str(exc))
    rows.append(result);print(k,result.get('original_exact_judged_payload'),result.get('original_grid_rgb_mae_vs_research'),flush=True)
out.write_text(json.dumps({'versions':{'pillow':Image.__version__,'numpy':np.__version__,'mupdf':fitz.VersionBind},'peak_process_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'rows':rows},indent=2)+'\n')
