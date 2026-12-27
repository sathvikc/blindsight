"""Independent FFmpeg/libaom sequence-track pixel/timing oracle, frozen before candidate."""
from pathlib import Path
import json,hashlib,subprocess,sys
import numpy as np
from PIL import Image
root=Path(sys.argv[1]);out=Path(sys.argv[2]);M=json.loads((root/'input-manifest.json').read_text());out.mkdir(exist_ok=True)
def sha(b):return hashlib.sha256(b).hexdigest()
for f in M['files']:assert sha((root/f['file']).read_bytes())==f['sha256']
specs=[
 ('star-8bpc.avifs',1,None,5,[1,2,3,4]),('sample.avif',1,None,24,[1,5,11,17,23]),
 ('cloth.avif',1,None,12,[1,3,7,11]),('water.avif',1,None,12,[1,3,7,11]),
 ('colors-animated-8bpc.avif',1,None,5,[1,2,3,4]),
 ('colors-animated-8bpc-alpha-exif-xmp.avif',2,3,5,[1,2,3,4]),
 ('colors-animated-12bpc-keyframes-0-2-3.avif',2,3,5,[1,2,3,4]),
 ('variable-alpha.avif',2,3,4,[1,2,3]),
 ('rotation-track.avif',1,None,4,[1,2,3]),
 ('star-8bpc-with-alpha.avifs',2,3,5,[1,2,3,4]),('star-12bpc-with-alpha.avifs',2,3,5,[1,2,3,4])]
rows=[]
def cmd(args):return subprocess.run(args,capture_output=True,check=True,timeout=60).stdout
def decode(p,track,pix,w,h,n,channels):
 # Explicit independent AV1 decoder; demuxed image sequence not the primary still.
 s=cmd(['ffmpeg','-v','error','-xerror','-threads','1','-c:v','libaom-av1','-noautorotate','-i',str(p),'-map',f'0:{track}','-fps_mode','passthrough','-pix_fmt',pix,'-threads','1','-f','rawvideo','-'])
 assert len(s)==w*h*n*channels,(p,track,len(s),w*h*n*channels)
 return np.frombuffer(s,dtype=np.uint8).reshape(n,h,w,channels)
for name,track,alpha,n,indices in specs:
 p=root/name;probe=json.loads(cmd(['ffprobe','-v','error','-show_streams','-show_frames','-select_streams',str(track),'-of','json',str(p)]))
 s=next(z for z in probe['streams'] if z['index']==track);w,h=s['width'],s['height'];assert int(s['nb_frames'])==n and len(probe['frames'])==n
 rgb=decode(p,track,'rgb24',w,h,n,3);a=decode(p,alpha,'gray',w,h,n,1) if alpha is not None else None
 rgbfile=name+'.rgb.npy';np.save(out/rgbfile,rgb)
 if a is not None:np.save(out/(name+'.alpha.npy'),a)
 rows.append(dict(file=name,track=track,alpha_track=alpha,count=n,size=[w,h],pix_fmt=s['pix_fmt'],side_data=s.get('side_data_list',[]),
  selected=indices,frames=[dict(index=i,timestamp_ms=round(float(z['best_effort_timestamp_time'])*1000),duration_ms=round(float(z['duration_time'])*1000),rgb_sha=sha(rgb[i].tobytes()),alpha_sha=None if a is None else sha(a[i].tobytes())) for i,z in enumerate(probe['frames'])]))
 print(name,n,[w,h],s['pix_fmt'],flush=True)
# Independently establish malformed selected sample refusal in FFmpeg with xerror.
errors=[]
for name in ('corrupt-selected.avif','truncated.avif'):
 p=subprocess.run(['ffmpeg','-v','error','-xerror','-threads','1','-c:v','libaom-av1','-i',str(root/name),'-map','0:1','-f','null','-'],capture_output=True,text=True)
 errors.append(dict(file=name,exit=p.returncode,stderr=p.stderr.strip().replace(str(root/name),name)))
(out/'oracle.json').write_text(json.dumps(dict(input_manifest_sha256=sha((root/'input-manifest.json').read_bytes()),rows=rows,malformed=errors),indent=2)+'\n')
print('oracle',sha((out/'oracle.json').read_bytes()))
