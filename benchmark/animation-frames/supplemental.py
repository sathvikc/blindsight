"""Additional predeclared QR control at index2, and OCR diagnostic audit."""
import hashlib,json,re,subprocess,sys
from pathlib import Path
import numpy as np
from blindsight import extract,__version__
from blindsight.context import load_context

root=Path.cwd()
def matte(a):
    v=a.astype(np.uint32);return ((v[:,:,:3]*v[:,:,3:4]+255*(255-v[:,:,3:4])+127)//255).astype(np.uint8)
def sha(a):return hashlib.sha256(a.tobytes()).hexdigest()
# Same frozen source bytes, QR was deliberately authored at index2 in prepare.py.
if __version__!="0.20.0":
    for id,ext in [('gif-document','gif'),('webp-document','webp')]:
        p=root/'prepared'/f'{id}.{ext}'
        if ext=='gif':
            cmd=['ffmpeg','-v','error','-threads','1','-ignore_loop','1','-i',str(p),'-frames:v','3','-fps_mode','passthrough','-f','rawvideo','-pix_fmt','rgba','-']
        else:cmd=['magick',str(p)+'[0-2]','-coalesce','-depth','8','rgba:-']
        arrays=np.frombuffer(subprocess.run(cmd,capture_output=True,check=True).stdout,np.uint8).reshape(3,240,320,4)
        actual=load_context(str(p),composite_alpha=True,frame_index=2)
        assert sha(np.asarray(actual.visual_pil.convert('RGB')))==sha(matte(arrays[2]))
        for backend in ('opencv','zxing'):
            before=extract(str(p),modules=['codes'],frame_index=0,codes_backend=backend).get('codes').data
            after=extract(str(p),modules=['codes'],frame_index=2,codes_backend=backend).get('codes').data
            assert before['count']==0 and after['codes']==[{'type':'QR','value':'FRAME-ONLY-2468'}],(id,backend,before,after)
            print(json.dumps(dict(id=id,backend=backend,before=before,after=after,index2_reference_sha256=sha(matte(arrays[2])))))
# Raw OCR data/availability repeated, mask random temp filename ONLY in diagnostic.
for i in range(3):
    m=extract(str(root/'originals/gif-orbit.gif'),modules=['ocr']).to_json()['modules']['ocr']
    assert m['available'] is False and m['data']=={}
    m['note']=re.sub(r'/tmp/tess_[^ ]+\.GIF','[temporary-file.GIF]',m['note'])
    print(json.dumps(dict(version=__version__,repeat=i,diagnostic=m)))
