"""Post-trial literal-offset diagnostics, not input to any matcher."""
from __future__ import annotations
import json
from pathlib import Path
import sys
import cv2
import numpy as np
from PIL import Image
from candidate import overlap,verify
ASSETS,RESULTS,OUT=map(Path,sys.argv[1:4])
def rgb(p):
    with Image.open(ASSETS/p) as im:return np.asarray(im.convert('RGB')).copy()
def raw_stats(a,b,off):
    first,second=overlap(*a.shape[:2],*off)
    l,t,r,v=first;x,y,X,Y=second
    aa=a[t:v,l:r];bb=b[y:Y,x:X]
    error=np.abs(aa.astype(np.int16)-bb.astype(np.int16))
    return {'exact_rgb_fraction':float((error.max(2)==0).mean()),'mean_rgb_error':float(error.mean()),
            'fraction_any_channel_gt24':float((error.max(2)>24).mean()),'overlap_area':int(aa.shape[0]*aa.shape[1])}
records=json.loads(RESULTS.read_text())
out=[]
for p in records:
    if p['expected']!='aligned':continue
    a,b=rgb(p['first']),rgb(p['second'])
    ga=cv2.cvtColor(a,cv2.COLOR_RGB2GRAY);gb=cv2.cvtColor(b,cv2.COLOR_RGB2GRAY)
    literal=verify(a,b,ga,gb,*p['offset'])
    c=p['results']['candidate']
    accepted_alternatives=[{'offset':v,**raw_stats(a,b,v)} for v in c.get('competing_offsets',[]) if v!=p['offset']]
    if c['status']=='aligned':
        for s in c['sample_tiles']:
            x,y,X,Y=s['first'];l,t,r,v=s['second']
            assert [x-l,y-t]==c['offset'] and [X-r,Y-v]==c['offset']
            err=np.abs(a[y:Y,x:X].astype(np.int16)-b[t:v,l:r].astype(np.int16))
            assert s['mean_rgb_error']==float(err.mean()) and s['fraction_error_gt24']==float((err.max(2)>24).mean())
    out.append({'id':p['id'],'source':p['source'],'kind':p['kind'],'truth_offset':p['offset'],
                'literal_full_overlap':raw_stats(a,b,p['offset']),
                'literal_witness':{k:v for k,v in literal.items() if k!='sample_tiles'},
                'candidate_status':c['status'],'candidate_reason':c.get('reason'),
                'competing_offsets_raw':accepted_alternatives})
OUT.write_text(json.dumps(out,indent=2)+'\n')
