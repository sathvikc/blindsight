"""Development-only comparison of segmentation and cleaning; never tune on confirmation."""
import json,sys,time
from pathlib import Path
from blindsight.context import load_context
from blindsight.modules import tables
import cv2
cv2.setNumThreads(1)
root=Path(sys.argv[1]); mode=sys.argv[2]
original=tables.pytesseract.image_to_data
def data(image,*args,**kwargs):
    if mode=='psm6':kwargs['config']='--psm 6'
    if mode=='mask-auto':kwargs.pop('config',None)
    return original(image,*args,**kwargs)
tables.pytesseract.image_to_data=data
results=[]
for item in json.loads((root/'manifest.json').read_text()):
    if 'cells' not in item:continue
    start=time.perf_counter()
    result=tables.run(load_context(str(root/item['file'])))
    results.append({'file':item['file'],'kind':item['kind'],'cells':item['cells'],'table':result,'ms':(time.perf_counter()-start)*1000})
Path(sys.argv[3]).write_text(json.dumps(results,indent=2))
