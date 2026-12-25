import json,sys
from pathlib import Path
import numpy as np
from PIL import Image
from blindsight import __version__,locate_image,compare_images,find_occurrences,measure_viewport_overlap
root=Path.cwd()
tiff=root/'prepared/tiff-6.tiff';display=root/'prepared/tiff-6-frame.png'
rng=np.random.default_rng(4401)
# New targeted controls, separate from frozen real/default scoring.
long=rng.integers(0,256,(440,240,3),dtype=np.uint8)
first=long[:300];second=long[140:440]
def tiff_display_pixels(a,path):
    exif=Image.Exif();exif[274]=6
    Image.fromarray(np.rot90(a,1)).save(path,exif=exif)
p=root/'prepared/pair-scroll-first.tiff';q=root/'prepared/pair-scroll-second.png';tiff_display_pixels(first,p);Image.fromarray(second).save(q)
patch=first[55:145,66:186];patchfile=root/'prepared/pair-patch.tiff';tiff_display_pixels(patch,patchfile)
ref=root/'prepared/pair-reference.png';Image.fromarray(first).save(ref)
for name,fn,a,b in [('locate',locate_image,tiff,display),('changes',compare_images,tiff,display),('occurrences',find_occurrences,patchfile,ref),('overlap',measure_viewport_overlap,p,q)]:
    try:
        r=fn(a,b)
        print(json.dumps(dict(name=name,version=__version__,result=r),ensure_ascii=False))
        if __version__!='0.19.2':raise AssertionError('transformed TIFF not refused')
    except ValueError as exc:
        assert __version__!='0.19.2' and 'nonidentity TIFF orientation' in str(exc)
        print(json.dumps(dict(name=name,version=__version__,error=str(exc))))
