import sys,json,time,os
from pathlib import Path
from PIL import PngImagePlugin
if os.environ.get("TEST_LOCAL_TARGET"):
 sys.path.insert(0,os.environ["TEST_LOCAL_TARGET"])
import blindsight
root=Path(sys.argv[1]);mode=sys.argv[2];decode=[]
old=PngImagePlugin.PngImageFile.load
def track(self,*a,**k):
 if self.tile: decode.append(list(self.size))
 return old(self,*a,**k)
PngImagePlugin.PngImageFile.load=track
def rss():
 d={line.split(':')[0]:int(line.split()[1]) for line in Path('/proc/self/status').read_text().splitlines() if line.startswith(('VmRSS:','VmHWM:'))};return d
before=rss();start=time.monotonic()
if mode=='occurrence':r=blindsight.find_occurrences(root/'near-query.png',root/'near-reference.png')
else:r=blindsight.measure_viewport_overlap(root/'near-viewport.png',root/'near-viewport.png')
print(json.dumps({'version':blindsight.__version__,'target':bool(os.environ.get('TEST_LOCAL_TARGET')),'case':mode,'before':before,'after':rss(),'seconds':time.monotonic()-start,'actual_pixel_decode_sizes':decode,'result':r}))
