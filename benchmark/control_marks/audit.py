"""Direct pixel audit of saved evidence; no detector invocation."""
import argparse
import json
import math
from pathlib import Path
import hashlib
import numpy as np
from blindsight.context import load_context


def audit(manifest, archive, cases):
    rows={r['name']:r for r in json.loads(manifest.read_text())}
    n=sample_count=interior_count=0
    for item in json.loads(archive.read_text()):
        case=cases/(item['name']+'.png')
        assert hashlib.sha256(case.read_bytes()).hexdigest()==rows[item['name']]['sha256']
        context=load_context(str(case));g=context.gray;ih,iw=g.shape
        for c in item['candidate']['payload']['controls']:
            x,y,w,h=[round(z*k) for z,k in zip(c['box'],(iw,ih,iw,ih))]
            s=min(w,h);pad=max(3,round(.41*s));tol=max(1,min(2,round(.055*s)))
            local=g[y-pad:y+h+pad,x-pad:x+w+pad]
            bg_samples=np.concatenate((local[:pad].ravel(),local[pad+h:].ravel(),local[pad:pad+h,:pad].ravel(),local[pad:pad+h,pad+w:].ravel()))
            bg=float(np.percentile(bg_samples,75));assert round(bg,2)==c['surround_background_luma']
            if c['kind']=='square':
                horizontal=np.rint(x+np.linspace(.10,.90,12)*(w-1)).astype(int)
                vertical=np.rint(y+np.linspace(.10,.90,12)*(h-1)).astype(int)
                support=[]
                for cy in (y,y+h-1):
                    support.append(sum(any(g[cy+d,px]<bg-24 for d in range(-tol,tol+1)) for px in horizontal))
                for cx in (x,x+w-1):
                    support.append(sum(any(g[py,cx+d]<bg-24 for d in range(-tol,tol+1)) for py in vertical))
                assert all(v>=9 for v in support)
                sample_count+=48
            else:
                cx=x+(w-1)/2;cy=y+(h-1)/2;hits=[]
                for i in range(32):
                    t=i*2*np.pi/32
                    hits.append(any(g[round(cy+((h-1)/2+d)*np.sin(t)),round(cx+((w-1)/2+d)*np.cos(t))]<bg-24 for d in range(-tol,tol+1)))
                support=[sum(hits[i:i+8]) for i in range(0,32,8)]
                assert min(support)>=6 and sum(support)>=28
                sample_count+=32
            assert support==c['outline_support'],(item['name'],c,support)
            vals=[];bvals=[];pix=[]
            for r in range(h):
                for col in range(w):
                    if c['kind']=='square':
                        in_mask=max(1,round(.22*h))<=r<h-max(1,round(.22*h)) and max(1,round(.22*w))<=col<w-max(1,round(.22*w))
                        in_bg=in_mask
                    else:
                        dx=col-(w-1)/2;dy=r-(h-1)/2
                        in_mask=(dx/(w*.29))**2+(dy/(h*.29))**2<=1
                        in_bg=(dx/(w*.36))**2+(dy/(h*.36))**2<=1
                    if in_mask:pix.append((r,col));vals.append(g[y+r,x+col])
                    if in_bg:bvals.append(g[y+r,x+col])
            ib=float(np.percentile(bvals,85));assert round(ib,2)==c['interior_background_luma']
            dark=[(r,col) for (r,col),v in zip(pix,vals) if v<ib-24]
            assert len(vals)==c['interior_pixels'] and len(dark)==c['interior_ink_pixels']
            f=len(dark)/len(vals)
            e=max((max(r for r,_ in dark)-min(r for r,_ in dark)+1)/h,(max(col for _,col in dark)-min(col for _,col in dark)+1)/w) if dark else 0.
            state='ambiguous' if ib<bg-38 else 'empty' if f<=.035 else 'marked' if f>=.11 and e>=.23 else 'ambiguous'
            assert state==c['state']
            n+=1;interior_count+=len(vals)
    return {'controls':n,'outline_samples':sample_count,'interior_samples':interior_count}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--manifest',type=Path,required=True);p.add_argument('--archive',type=Path,required=True);p.add_argument('--cases',type=Path,required=True);a=p.parse_args()
    print(json.dumps(audit(a.manifest,a.archive,a.cases),sort_keys=True))
