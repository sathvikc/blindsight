"""Supplemental independent decoder check, prompted by Blueball discrepancy."""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from run import selected, independent, white, digest

path = Path(sys.argv[1])
assert digest(path.read_bytes()) == "042e56800954bef63e6ee8040e4be9c52067284f2898273c1dcde5446e896071"
cmd = ["ffmpeg", "-v", "error", "-i", str(path), "-frames:v", "9", "-f", "rawvideo", "-pix_fmt", "rgba", "-"]
frames = np.frombuffer(subprocess.check_output(cmd), np.uint8).reshape(-1,100,100,4)
assert len(frames) == 9
rows=[]
for i in (0,1,4,8):
    a,b,_=selected(path,i)
    c,d=independent(path,i)
    f=frames[i]
    rows.append({"index":i,"ffmpeg_raw_sha256":digest(f.tobytes()),
                 "selected_raw_differing_pixels":int(np.any(a!=f,axis=2).sum()),
                 "selected_white_differing_pixels":int(np.any(b!=white(f),axis=2).sum()),
                 "pillow_raw_differing_pixels":int(np.any(c!=f,axis=2).sum()),
                 "pillow_white_differing_pixels":int(np.any(d!=white(f),axis=2).sum())})
print(json.dumps({"version":subprocess.check_output(["ffmpeg","-version"],text=True).splitlines()[0],"rows":rows},indent=2))
