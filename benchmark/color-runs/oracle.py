"""Independent byte-based mask/runs; freeze before any baseline or prototype calls."""
import hashlib,json,subprocess
from pathlib import Path
import cv2

f=json.loads(Path('freeze.json').read_text());decodes={};out={'freeze_sha256':hashlib.sha256(Path('freeze.json').read_bytes()).hexdigest(),'source_rgb_sha256':{},'plans':{}}
def raw(source):
    path='rasters/'+source+'.png';meta=f['rasters'][path];w,h=meta['size']
    assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==meta['sha256']
    data=subprocess.check_output(['magick',path,'-alpha','off','-depth','8','rgb:-'])
    assert len(data)==w*h*3
    arr=cv2.imread(path,cv2.IMREAD_UNCHANGED)
    assert tuple(arr.shape)==(h,w,3),(path,arr.shape)
    assert arr[:,:,::-1].tobytes()==data
    out['source_rgb_sha256'][source]=hashlib.sha256(data).hexdigest()
    return w,h,data

def scan(w,h,data,axis,index,span,target):
    runs=[];begin=None;count=0
    for i in range(*span):
        x,y=(index,i) if axis=='columns' else (i,index)
        match=data[3*(y*w+x):3*(y*w+x)+3]==target
        if match:
            count+=1
            if begin is None:begin=i
        elif begin is not None:
            runs.append([begin,i]);begin=None
    if begin is not None:runs.append([begin,span[1]])
    return dict(index=index,matched_pixels=count,run_count=len(runs),runs=runs)

for plan in f['plans']:
    source=plan['source']
    if source not in decodes:decodes[source]=raw(source)
    w,h,data=decodes[source];target=bytes.fromhex(plan['color'][1:]);rows=[scan(w,h,data,plan['axis'],p,plan['span'],target) for p in plan['positions']]
    out['plans'][plan['id']]=rows;print(plan['id'],len(rows),'nonempty',sum(bool(r['runs']) for r in rows),'multiple',sum(r['run_count']>1 for r in rows),'max',max(r['run_count'] for r in rows))
Path('oracle.json').write_text(json.dumps(out,separators=(',',':'))+'\n')
