"""Score frozen controls from decoded raster dimensions. Candidate imported only at evaluation."""
from __future__ import annotations
import argparse, hashlib, json, math, time
from pathlib import Path
import cv2
import numpy as np
from blindsight.context import load_context

def baseline(ctx):
    """Small square/circle contour baseline without grouping or witnessed sides."""
    g=ctx.gray;h,w=g.shape
    _,m=cv2.threshold(g,0,255,cv2.THRESH_BINARY_INV+cv2.THRESH_OTSU)
    contours,_=cv2.findContours(m,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
    controls=[]
    for c in contours:
        x,y,a,b=cv2.boundingRect(c)
        if not 8<=a<=64 or not 8<=b<=64 or not .77<=a/b<=1.3:continue
        peri=cv2.arcLength(c,True)
        if peri<=0:continue
        approx=cv2.approxPolyDP(c,.05*peri,True)
        area=cv2.contourArea(c)
        if len(approx)==4 and area/(a*b)>.65:kind='square'
        elif 4*math.pi*area/(peri**2)>.6 and len(approx)>4:kind='circle'
        else:continue
        patch=m[y+max(1,b//4):y+b-max(1,b//4),x+max(1,a//4):x+a-max(1,a//4)]
        state='marked' if patch.size and np.mean(patch>0)>.09 else 'empty'
        controls.append(dict(box=[x/w,y/h,a/w,b/h],kind=kind,state=state))
    return {'controls':controls}

def matches(truth,preds,w,h):
    ps=[[p['box'][0]*w,p['box'][1]*h,p['box'][2]*w,p['box'][3]*h] for p in preds]
    options=[]
    for i,t in enumerate(truth):
        x,y,a,b=t['box']
        for j,p in enumerate(preds):
            px,py,pa,pb=ps[j]
            d=math.hypot((px+pa/2-x-a/2)/a,(py+pb/2-y-b/2)/b)
            if p['kind']==t['kind'] and d<=.38 and .55<=pa/a<=1.65 and .55<=pb/b<=1.65:options.append((d,i,j))
    ti=set();pi=set(); pairs=[]
    for d,i,j in sorted(options):
        if i in ti or j in pi:continue
        ti.add(i);pi.add(j)
        pairs.append(dict(truth=i,pred=j,center_error=round(d,5),truth_state=truth[i]['state'],state=preds[j]['state']))
    supported=sum(t['state']!='ambiguous' for t in truth)
    correct=sum(p['truth_state']!='ambiguous' and p['truth_state']==p['state'] for p in pairs)
    wrong=sum(p['truth_state']!='ambiguous' and p['state']!='ambiguous' and p['truth_state']!=p['state'] for p in pairs)
    return dict(truth=len(truth),supported=supported,located=len(pairs),correct=correct,wrong=wrong,extra=len(preds)-len(pairs),pairs=pairs,missed=[i for i in range(len(truth)) if i not in ti],extra_indices=[j for j in range(len(preds)) if j not in pi])
def evaluate(manifest,cases,split,out):
    from blindsight.modules import control_marks
    results=[]
    for row in json.loads(manifest.read_text()):
        if row['split']!=split:continue
        path=cases/(row['name']+'.png')
        assert hashlib.sha256(path.read_bytes()).hexdigest()==row['sha256']
        ctx=load_context(str(path))
        result=dict(name=row['name'],group=row['group'])
        for label,f in [('baseline',baseline),('candidate',control_marks.run)]:
            t=time.monotonic();data=f(ctx); ms=(time.monotonic()-t)*1000
            result[label]={'payload':data,'score':matches(row['truth'],data.get('controls',[]),row['width'],row['height']),'ms':round(ms,3)}
        results.append(result)
    out.write_text(json.dumps(results,indent=2)+'\n')
    for group in sorted(set(r['group'] for r in results)):
        rows=[r for r in results if r['group']==group]
        for label in ('baseline','candidate'):
            x=[r[label]['score'] for r in rows]
            print(group,label,len(x),{k:sum(z[k] for z in x) for k in ('truth','supported','located','correct','wrong','extra')},'negative scenes',sum(z['truth']==0 and z['extra']>0 for z in x))
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--manifest',type=Path,required=True);a.add_argument('--cases',type=Path,required=True);a.add_argument('--split',choices=('dev','confirm','challenge'),required=True);a.add_argument('--out',type=Path,required=True);v=a.parse_args();evaluate(v.manifest,v.cases,v.split,v.out)
