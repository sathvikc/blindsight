"""Measure frozen inputs and the existing application view; run once per revision."""
from pathlib import Path
import hashlib,json,sys,time,resource,subprocess,warnings
import numpy as np,cv2
from PIL import Image
from blindsight.context import load_context
from blindsight import extract
from blindsight.mcp_server import _extract_from_source
HERE=Path(__file__).resolve().parent
root,out=map(Path,sys.argv[1:3]);rows=json.loads((HERE/'frozen.json').read_text());phase=sys.argv[3]
H=lambda b:hashlib.sha256(b).hexdigest()
digest=lambda o:H(json.dumps(o,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode())
modules=['stats','colors','structure','indexed_color']
def view(path,composite=True,frame='native'):
    t=time.perf_counter();ctx=load_context(str(path),composite_alpha=composite,coordinate_frame=frame)
    try:
        pixels=np.asarray(ctx.visual_pil.convert('RGB'));working=H(ctx.rgb.tobytes())
        return dict(full_rgb_sha256=H(pixels.tobytes()),working_rgb_sha256=working,shape=list(pixels.shape),seconds=round(time.perf_counter()-t,6),full_gray=pixels[:,:,0].copy())
    finally:ctx.pil.close()
def error(p,target):
    delta=np.abs(p.astype('int16')-target.astype('int16'))
    return dict(equal_pct=round(float((delta==0).mean()*100),6),mae=round(float(delta.mean()),6),max_error=int(delta.max()),error_ge_32_pct=round(float((delta>=32).mean()*100),6),white_pct=round(float((p==255).mean()*100),6),distinct=int(np.unique(p).size))
def magick(p,depth):
    cmd=['magick','-limit','thread','1','-limit','memory','256MiB','-limit','map','512MiB',str(p),'+profile','*','-depth',str(depth),'-endian','MSB','gray:-']
    return subprocess.check_output(cmd,stderr=subprocess.PIPE)
def result(row):
    p=root/row['file'];assert H(p.read_bytes())==row['sha256'],p
    r=dict(file=p.name,kind=row['kind'],origin=row['origin'])
    try:
        with warnings.catch_warnings():warnings.simplefilter('ignore');v=view(p)
    except Exception as e:
        r.update(error_type=type(e).__name__,error=str(e));return r
    r.update({k:x for k,x in v.items() if k!='full_gray'})
    r['pairwise_working_hash']=view(p,False)['working_rgb_sha256']
    d=extract(str(p),modules=modules);r['descriptor_modules_sha256']=digest(d.to_json()['modules']);r['stats']=d.get('stats').data
    r['descriptor_bytes']=len(json.dumps(d.to_json(),separators=(',',':')).encode())
    if row['kind']=='positive':
        a=cv2.imread(str(p),cv2.IMREAD_UNCHANGED);assert a.dtype==np.uint16 and a.ndim==2 and H(a.astype('>u2').tobytes())==row['raw_samples_sha256'],p
        target=((a.astype(np.uint32)+128)//257).astype('uint8');assert H(target.tobytes())==row['gray8_sha256']
        r['application_vs_frozen']=error(v['full_gray'],target)
        if phase=='base':
            b=cv2.imread(str(p),cv2.IMREAD_GRAYSCALE|cv2.IMREAD_IGNORE_ORIENTATION)
            m=np.frombuffer(magick(p,8),dtype='uint8').reshape(target.shape)
            r['opencv_8bit_vs_frozen']=error(b,target);r['imagemagick_8bit_vs_frozen']=error(m,target)
            r['target_white_pct']=round(float((target==255).mean()*100),6);r['target_distinct']=int(np.unique(target).size)
        # Explicit stored-raster coordinate frame; same mapped PNG8 is the control.
        t=Image.fromarray(target).convert('RGB');proxy=root/'proxy.png';t.save(proxy)
        expected=view(proxy);r['proxy_working_exact']=r['working_rgb_sha256']==expected['working_rgb_sha256']
        e=extract(str(proxy),modules=modules)
        r['proxy_module_exact']=[k for k in modules if d.get(k).data==e.get(k).data and d.get(k).available==e.get(k).available]
        if min(t.size)>=4:
            crop=(.125,.2,.875,.8);w,h=t.size
            box=(round(crop[0]*w),round(crop[1]*h),round(crop[2]*w),round(crop[3]*h))
            tc=t.crop(box);cp=root/'proxy-crop.png';tc.save(cp)
            cd=_extract_from_source(str(p),modules=modules,crop=crop)
            ce=extract(str(cp),modules=modules)
            r['native_crop_box_exact']=cd.region['box_pixels']==list(box)
            r['native_crop_modules_exact']=[k for k in modules if cd.get(k).data==ce.get(k).data and cd.get(k).available==ce.get(k).available]
        if p.name=='oriented.png':
            vd=view(p,frame='display');td=t.transpose(Image.Transpose.ROTATE_270)
            assert vd['shape']==[td.height,td.width,3]
            r['display_rgb_exact']=vd['full_rgb_sha256']==H(np.asarray(td).tobytes())
            crop=(.125,.2,.875,.8);w,h=td.size
            box=tuple(round(x*d) for x,d in zip(crop,(w,h,w,h)));cp=root/'proxy-crop.png';td.crop(box).save(cp)
            cd=_extract_from_source(str(p),modules=modules,crop=crop,coordinate_frame='display');ce=extract(str(cp),modules=modules)
            r['display_crop_box_exact']=cd.region['box_pixels']==list(box)
            r['display_crop_modules_exact']=[k for k in modules if cd.get(k).data==ce.get(k).data and cd.get(k).available==ce.get(k).available]
        try:extract(str(p),modules=['stats'],color_mode='icc-srgb')
        except ValueError:r['icc_refused']=True
        else:r['icc_refused']=False
    r['peak_rss_kib']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return r
if len(sys.argv)>4:
    row=next(x for x in rows if x['file']==sys.argv[4])
    print(json.dumps(result(row),ensure_ascii=False));sys.exit(0)
results=[]
for row in rows:
    cmd=[sys.executable,__file__,str(root),str(out),phase,row['file']]
    r=subprocess.run(cmd,capture_output=True,text=True,check=True)
    x=json.loads(r.stdout);results.append(x);print(row['file'],x.get('application_vs_frozen'),x.get('error_type'),flush=True)
    out.write_text(json.dumps(results,indent=2,ensure_ascii=False)+'\n')
