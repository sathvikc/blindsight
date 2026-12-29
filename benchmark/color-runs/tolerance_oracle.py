import hashlib,json,subprocess
from pathlib import Path
import cv2
f=json.loads(Path('freeze.json').read_text());add=json.loads(Path('tolerance-freeze.json').read_text());assert hashlib.sha256(Path('freeze.json').read_bytes()).hexdigest()==add['base_freeze_sha256']
out={};raw={}
for p in add['plans']:
    path='rasters/'+p['source']+'.png';w,h=f['rasters'][path]['size'];assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==f['rasters'][path]['sha256']
    if path not in raw:
        data=subprocess.check_output(['magick',path,'-alpha','off','-depth','8','rgb:-']);assert cv2.imread(path,cv2.IMREAD_UNCHANGED)[:,:,::-1].tobytes()==data;raw[path]=data
    data=raw[path];target=tuple(bytes.fromhex(p['color'][1:]));rows=[]
    for i in p['positions']:
        runs=[];begin=None;count=0
        for j in range(*p['span']):
            x,y=(i,j) if p['axis']=='columns' else (j,i)
            match=all(abs(v-c)<=p['tolerance'] for v,c in zip(data[3*(y*w+x):3*(y*w+x)+3],target))
            if match:
                count+=1
                if begin is None:begin=j
            elif begin is not None:runs.append([begin,j]);begin=None
        if begin is not None:runs.append([begin,p['span'][1]])
        rows.append({'index':i,'matched_pixels':count,'run_count':len(runs),'runs':runs})
    out[p['id']]=rows;print(p['id'],len(rows),'nonempty',sum(bool(r['runs']) for r in rows),'multiple',sum(r['run_count']>1 for r in rows))
Path('tolerance-oracle.json').write_text(json.dumps(out,separators=(',',':'))+'\n')
