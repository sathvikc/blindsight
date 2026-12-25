"""Separate independent evidence for the APNG later-frame refusal."""
from pathlib import Path
import json,subprocess,sys
import numpy as np
from PIL import Image
root=Path(sys.argv[1]);p=root/'prepared/apng-alpha-over.png'
def ffmpeg(path,n,w,h):
    cmd=['ffmpeg','-v','error','-threads','1','-ignore_loop','1','-i',str(path),'-frames:v',str(n),'-fps_mode','passthrough','-f','rawvideo','-pix_fmt','rgba','-']
    return np.frombuffer(subprocess.run(cmd,capture_output=True,check=True).stdout,np.uint8).reshape(n,h,w,4)
with Image.open(p) as im:
    im.seek(1);actual=im.convert('RGBA').getpixel((20,20))
external=ffmpeg(p,2,96,80)[1,20,20].tolist()
alpha=128/255+(128/255)*(1-128/255)
math=[round(255*(128/255)*(1-128/255)/alpha),round(255*(128/255)/alpha),0,round(alpha*255)]
assert list(actual)!=math
fixture=root/'fixture-images/animated.PNG'
with Image.open(fixture) as im:
    w,h=im.size
    # Sequential consumers render each frame before seeking onward; this
    # reveals a state-dependent Pillow APNG discrepancy at index 2.
    for index in range(3):
        im.seek(index)
        native=np.asarray(im.convert('RGBA')).copy()
with Image.open(fixture) as im:
    im.seek(2)
    direct=np.asarray(im.convert('RGBA')).copy()
other=ffmpeg(fixture,3,w,h)[2]
def matte(a):
    v=a.astype(np.uint32);return ((v[:,:,:3]*v[:,:,3:4]+255*(255-v[:,:,3:4])+127)//255).astype(np.uint8)
def error(a):
    diff=np.abs(matte(a).astype(np.int16)-matte(other).astype(np.int16))
    return dict(pixel_fraction_different=float((diff.max(axis=2)>0).mean()),max_channel_error=int(diff.max()))
print(json.dumps(dict(control_pixel=dict(pillow=list(actual),ffmpeg=external,source_over_math=math),
                      published_fixture_index2_sequential=error(native),
                      published_fixture_index2_direct_seek=error(direct)),indent=2))
