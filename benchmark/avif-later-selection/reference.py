"""Sequential public Pillow reference, independent FFmpeg differences and strict failure observations."""
from pathlib import Path
import hashlib,json,sys
import numpy as np
from PIL import Image,features,__version__
root,oracle,out=map(Path,sys.argv[1:]);M=json.loads((oracle/'oracle.json').read_text());rows=[]
def sha(a):return hashlib.sha256(np.asarray(a).tobytes()).hexdigest()
def white(a):
 if a.shape[-1]==3:return a
 rgb=a[:,:,:3].astype(np.int32);alpha=a[:,:,3:4].astype(np.int32)
 return ((rgb*alpha+255*(255-alpha)+127)//255).astype(np.uint8)
for spec in M['rows']:
 name=spec['file'];ff=np.load(oracle/(name+'.rgb.npy'));alphap=oracle/(name+'.alpha.npy');alpha=np.load(alphap) if alphap.exists() else None
 if alpha is not None:ff=np.concatenate([ff,alpha],axis=3)
 fv=np.stack([white(z) for z in ff]);records=[]
 try:
  with Image.open(root/name) as im:
   assert im.n_frames==spec['count'] and list(im.size)==spec['size']
   for i in range(im.n_frames):
    im.seek(i);im.load();raw=np.asarray(im.convert('RGBA' if alpha is not None else 'RGB'));vis=white(raw)
    err=np.abs(vis.astype(np.int16)-fv[i].astype(np.int16));all_err=np.abs(fv.astype(np.int16)-vis.astype(np.int16)).mean(axis=(1,2,3))
    rawerr=np.abs(raw[:,:,:3].astype(np.int16)-ff[i,:,:,:3].astype(np.int16))
    records.append(dict(index=i,mode=im.mode,raw_sha=sha(raw),white_sha=sha(vis),duration=im.info.get('duration'),timestamp=im.info.get('timestamp'),
       rgb_raw_mae=float(rawerr.mean()),white_mae=float(err.mean()),white_p99=float(np.percentile(err,99)),white_max=int(err.max()),
       nearest_ffmpeg_frames=np.flatnonzero(np.isclose(all_err,all_err.min(),rtol=0,atol=1e-9)).tolist(),alpha_max=None if alpha is None else int(np.abs(raw[:,:,3].astype(np.int16)-alpha[i,:,:,0].astype(np.int16)).max())))
   rows.append(dict(file=name,frames=records,refused=False))
 except (OSError,ValueError,EOFError,RuntimeError) as exc:rows.append(dict(file=name,frames=records,refused=True,error_type=type(exc).__name__,error=str(exc).replace(str(root/name),name)))
 print(name,'frames',len(records),'refused',rows[-1]['refused'], 'max white mean',max((r['white_mae'] for r in records),default=None),flush=True)
neg=[]
for name,index in [('corrupt-selected.avif',0),('corrupt-selected.avif',3),('truncated.avif',1),('white_1x1.avif',1)]:
 try:
  with Image.open(root/name) as im:im.seek(index);im.load();neg.append(dict(file=name,index=index,decoded=True,sha=sha(im)))
 except (OSError,ValueError,EOFError,RuntimeError) as exc:neg.append(dict(file=name,index=index,decoded=False,error_type=type(exc).__name__,error=str(exc).replace(str(root/name),name)))
out.write_text(json.dumps(dict(pillow=__version__,libavif=features.version('avif'),rows=rows,negative=neg),indent=2)+'\n')
