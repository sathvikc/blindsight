"""Score frozen HEIF primary samples without persisting raw source metadata."""
from pathlib import Path
import hashlib,json,sys,time,subprocess,tempfile,resource,warnings
from PIL import Image
import numpy as np
import pillow_heif
from blindsight import extract
from blindsight.context import load_context
from blindsight.mcp_server import _extract_from_source
from blindsight.animation import animation_abstention_reason
from primary_proxy import convert

HERE=Path(__file__).resolve().parent
root,out=map(Path,sys.argv[1:3]);rows=json.loads((HERE/'frozen.json').read_text())
H=lambda b:hashlib.sha256(b).hexdigest()
modules=['stats','colors','structure','indexed_color']

def safe_error(fn):
    try:fn()
    except Exception as e:return type(e).__name__
    return None

def image_pixels(source):
    with Image.open(source) as im:
        im.load();return np.asarray(im.convert('RGBA'))

def native_matte(a):
    rgb=a[:,:,:3].astype(np.uint32);alpha=a[:,:,3:4].astype(np.uint32)
    return ((rgb*alpha+255*(255-alpha)+127)//255).astype(np.uint8)

def measure(row):
    source=root/row['file'];assert H(source.read_bytes())==row['sha256']
    r=dict(file=row['file'],kind=row['kind'],origin=row['origin'])
    r['without_registration_error']=safe_error(lambda:extract(str(source),modules=['stats']))
    pillow_heif.register_heif_opener(thumbnails=False,depth_images=False,aux_images=False,decode_threads=1)
    try:
        t=time.perf_counter()
        with Image.open(source) as im:
            idx=im.tell(); n=getattr(im,'n_frames',1)
            initial=im.size
            r.update(decoder_format=im.format,decoder_mime=getattr(im,'custom_mimetype',None),decoder_index=idx,decoder_count=n,
                     primary_mark=im.info.get('primary'),decoder_bit_depth=im.info.get('bit_depth'),
                     icc_present=bool(im.info.get('icc_profile')),nclx_present=bool(im.info.get('nclx_profile')),
                     original_orientation=im.info.get('original_orientation'),before_decode_size=list(initial),
                     still_only_abstention=animation_abstention_reason(im))
            im.load();r.update(decoded_size=list(im.size),decoded_mode=im.mode)
            a=np.asarray(im.convert('RGBA'));r['decoder_rgba_sha256']=H(a.tobytes())
            r['source_decode_seconds']=round(time.perf_counter()-t,6)
            r['alpha_counts']=[int((a[:,:,3]==0).sum()),int(((a[:,:,3]>0)&(a[:,:,3]<255)).sum()),int((a[:,:,3]==255).sum())]
            # Only the Boolean presence of metadata; do not serialize GPS values.
            ex=im.getexif();r['gps_presence']=bool(ex.get_ifd(0x8825)) if hasattr(ex,'get_ifd') else False
            r['decoder_exif_orientation']=ex.get(274)
    except Exception as e:
        r['decoder_error']=type(e).__name__
        r['registered_extract_error']=safe_error(lambda:extract(str(source),modules=['stats']))
        return r
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp);p=tmp/'proxy.png';ref=tmp/'reference.png'
        if 'reference_rgba_sha256' in row:
            cmd=['magick','-limit','thread','1','-limit','memory','256MiB','-limit','map','512MiB','-define','heic:primary-image=true',str(source),'+profile','*','-depth','8','PNG32:'+str(ref)]
            proc=subprocess.run(cmd,capture_output=True,timeout=60)
            if not proc.returncode and ref.exists():
                b=image_pixels(ref);assert H(b.tobytes())==row['reference_rgba_sha256']
                r['reference_size_match']=a.shape==b.shape
                if a.shape==b.shape:
                    delta=np.abs(a[:,:,:3].astype(np.int16)-b[:,:,:3].astype(np.int16))
                    r.update(reference_rgba_exact=bool(np.array_equal(a,b)),
                             reference_rgb_mae=round(float(delta.mean()),6),reference_rgb_max=int(delta.max()),
                             reference_rgb_pct_channels_within_3=round(float((delta<=3).mean()*100),6),
                             reference_alpha_exact=bool(np.array_equal(a[:,:,3],b[:,:,3])))
                    del delta
                del b;ref.unlink()
        r['collection_default_refusal']=safe_error(lambda:convert(source,p,allow_collection=False))
        if p.exists():
            p.unlink()
        t=time.perf_counter()
        try:
            receipt=convert(source,p,allow_collection=row['kind']=='collection')
            r['proxy_scope']=receipt
            r['proxy_png_bytes']=p.stat().st_size
            r['proxy_seconds']=round(time.perf_counter()-t,6)
            with Image.open(p) as im:
                assert not im.info,'metadata unexpectedly copied'
                r['proxy_raw_rgba_exact']=np.array_equal(np.asarray(im.convert('RGBA')),a)
        except Exception as e:r['proxy_error']=type(e).__name__
        if row.get('primary_rgb'):
            r['actual_primary_mean_rgb']=a[:,:,:3].mean(axis=(0,1)).round(3).tolist()
        if 'expected_primary_index'in row:
            r['expected_primary_matches']=idx==row['expected_primary_index'] and n==row['expected_top_count']
        r['strict_display_error']=safe_error(lambda:extract(str(source),modules=['stats'],coordinate_frame='display'))
        r['strict_icc_error']=safe_error(lambda:extract(str(source),modules=['stats'],color_mode='icc-srgb'))
        r['later_frame_error']=safe_error(lambda:extract(str(source),modules=['stats'],frame_index=1))
        d=None
        try:
            t=time.perf_counter();c=load_context(str(source),composite_alpha=True)
            r['direct_context_seconds']=round(time.perf_counter()-t,6)
            r['direct_full_matte_exact']=np.array_equal(np.asarray(c.visual_pil.convert('RGB')),native_matte(a))
            r['direct_working_hash']=H(c.rgb.tobytes());r['direct_size']=[c.width,c.height]
            r['direct_source_frame']=c.source_frame;r['direct_source_orientation']=c.source_orientation
            c.pil.close();del c
            d=extract(str(source),modules=modules)
            r['direct_descriptor_bytes']=len(json.dumps(d.to_json(),separators=(',',':')).encode())
            ex=extract(str(source),modules=['exif']).get('exif')
            r['exif_module_gps_presence_only']=ex.available and ex.data.get('gps')=='available'
        except Exception as e:r['registered_extract_error']=type(e).__name__
        if p.exists():
            e=extract(str(p),modules=modules)
            r['proxy_descriptor_bytes']=len(json.dumps(e.to_json(),separators=(',',':')).encode())
            if d is not None:
                r['proxy_module_exact']=[k for k in modules if d.get(k).available==e.get(k).available and d.get(k).data==e.get(k).data]
                r['direct_proxy_working_exact']=H(load_context(str(p),composite_alpha=True).rgb.tobytes())==r['direct_working_hash']
                box=(.2,.15,.8,.85);w,h=a.shape[1],a.shape[0]
                expected=[round(c*n) for c,n in zip(box,(w,h,w,h))]
                try:
                    crop=_extract_from_source(str(source),modules=modules,crop=box)
                    pcrop=_extract_from_source(str(p),modules=modules,crop=box)
                    r['crop_box_exact']=crop.region['box_pixels']==pcrop.region['box_pixels']==expected
                    r['crop_module_exact']=[k for k in modules if crop.get(k).available==pcrop.get(k).available and crop.get(k).data==pcrop.get(k).data]
                except Exception as err:r['crop_error']=type(err).__name__
            # OCR only on a documented public synthetic chart: no identity inference.
            if row['file']=='basic-8bit-srgb.heic':
                orig=extract(str(source),modules=['ocr']).get('ocr')
                copy=extract(str(p),modules=['ocr']).get('ocr')
                r.update(direct_ocr_available=orig.available,proxy_ocr_available=copy.available)
        r['harness_peak_rss_kib']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return r
if len(sys.argv)>3:
    row=next(r for r in rows if r['file']==sys.argv[3])
    print(json.dumps(measure(row),ensure_ascii=False));sys.exit(0)
res=[]
for row in rows:
    p=subprocess.run([sys.executable,__file__,str(root),str(out),row['file']],capture_output=True,text=True,check=True)
    r=json.loads(p.stdout);res.append(r)
    out.write_text(json.dumps(res,indent=2)+'\n')
    print(row['file'],r.get('decoder_error'),r.get('registered_extract_error'),r.get('proxy_error'),r.get('reference_rgb_mae'),flush=True)
