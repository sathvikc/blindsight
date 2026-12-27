"""Installed selected-frame parity with same-build sequential decoder plus external PNG proxy."""
from pathlib import Path
import hashlib,json,os,sys,tempfile,time,statistics
from PIL import Image,__version__,features
import numpy as np
from blindsight import extract
from blindsight.context import load_context
from blindsight.mcp_server import _extract_from_source
root,oracle,reference,out=map(lambda x:Path(x).resolve(),sys.argv[1:])
M=json.loads((oracle/'oracle.json').read_text());R={r['file']:r for r in json.loads(reference.read_text())['rows']}
def sha(a):return hashlib.sha256(np.asarray(a).tobytes()).hexdigest()
rows=[];os.chdir(root)
for s in M['rows']:
 name=s['file'];p=Path(name);r=R[name]
 for i in s['selected']:
  if r['refused']:
   try:extract(str(p),frame_index=i,modules=['stats'])
   except (ValueError,OSError,RuntimeError,EOFError) as e: rows.append(dict(file=name,index=i,status='refused',error_type=type(e).__name__))
   else:raise AssertionError('unexpected accepted decoder-refused asset')
   continue
  expected=r['frames'][i]
  t=time.perf_counter();ctx=load_context(str(p),frame_index=i,composite_alpha=True);raw=ctx.pil.convert('RGBA' if s['alpha_track'] is not None else 'RGB')
  direct_ms=(time.perf_counter()-t)*1000
  assert sha(raw)==expected['raw_sha'] and sha(ctx.visual_pil)==expected['white_sha']
  assert list(ctx.pil.size)==s['size']
  scope=ctx.source_frame
  assert scope['decoder_frame_index']==scope['animation_frame_index']==i and scope['decoder_frame_count']==s['count']
  assert scope['duration_ms']==expected['duration'] and scope['loop_field'] is None
  assert abs(scope['duration_ms']-s['frames'][i]['duration_ms'])<=1
  assert i in expected['nearest_ffmpeg_frames'] and expected['white_mae']<=8
  d=extract(str(p),frame_index=i,modules=['stats','colors']).to_json()
  crop=_extract_from_source(str(p),frame_index=i,crop=(.125,.25,.875,.75),modules=['stats','colors']).to_json()
  assert d['source_frame']==crop['source_frame']==scope
  with tempfile.TemporaryDirectory() as tmp:
   proxy=Path(tmp)/'proxy.png'
   t=time.perf_counter()
   with Image.open(p) as im:
    im.seek(i);im.load();im.convert(raw.mode).save(proxy)
   proxy_d=extract(str(proxy),modules=['stats','colors']).to_json()
   proxy_ms=(time.perf_counter()-t)*1000
   assert d['modules']==proxy_d['modules']
   b=crop['region']['box_pixels'];raw.crop(b).save(proxy)
   assert crop['modules']==extract(str(proxy),modules=['stats','colors']).to_json()['modules']
  rows.append(dict(file=name,index=i,status='measured',raw_sha=expected['raw_sha'],white_sha=expected['white_sha'],scope=scope,overview=d,crop=crop,direct_context_ms=direct_ms,proxy_extract_ms=proxy_ms))
 print(name,len([q for q in rows if q['file']==name]),flush=True)
neg=[]
for name,index,kwargs in [('white_1x1.avif',1,{}),('star-8bpc.avifs',5,{}),('sample.avif',24,{}),('sample.avif',32,{}),('sample.avif',-1,{}),('sample.avif',True,{}),('corrupt-selected.avif',3,{}),('truncated.avif',1,{}),('too-many-bytes.avif',1,{}),('work-cap.avif',31,{}),('rotation-track.avif',1,{'coordinate_frame':'display'}),('rotation-track.avif',1,{'color_mode':'icc-srgb'})]:
 try:extract(name,frame_index=index,modules=['stats'],**kwargs)
 except (ValueError,OSError,EOFError,RuntimeError) as e:neg.append(dict(file=name,index=index,kwargs=kwargs,error_type=type(e).__name__,error=str(e).replace(str(root/name),name)))
 else:raise AssertionError((name,index,kwargs))
d=extract('corrupt-selected.avif',modules=['stats','colors']).to_json();assert d['source_frame']['decoder_frame_index']==0
with Image.open(root/'corrupt-selected.avif') as image:image.load();assert sha(image.convert('RGB'))==R['star-8bpc.avifs']['frames'][0]['raw_sha']
out.write_text(json.dumps(dict(pillow=__version__,libavif=features.version('avif'),rows=rows,negatives=neg,corrupt_frame_zero=d),indent=2)+'\n')
print('selected measured',sum(r['status']=='measured' for r in rows),'decoder-refused',sum(r['status']=='refused' for r in rows),'negative',len(neg))
