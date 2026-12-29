"""Research only: compare current public color batch, local direct mask, and compact one-decode projection."""
import hashlib,json,math,statistics,time
from pathlib import Path
import numpy as np
import cv2
from PIL import Image
from blindsight import measure_color_regions,measure_color_regions_batch,measure_color_runs
from blindsight import color_regions as native

cv2.setNumThreads(1)
f=json.loads(Path('freeze.json').read_text());oracle=json.loads(Path('oracle.json').read_text());assert oracle['freeze_sha256']==hashlib.sha256(Path('freeze.json').read_bytes()).hexdigest()

def compact(x):return len(json.dumps(x,separators=(',',':'),ensure_ascii=False).encode())
def image_info(plan):
    path=Path('rasters')/(plan['source']+'.png');w,h=f['rasters'][str(path)]['size'];return path,w,h

def box(plan,index):
    start,end=plan['span'];return [index,start,index+1,end] if plan['axis']=='columns' else [start,index,end,index+1]

def crop_queries(plan,w,h):
    return [{'color':plan['color'],'min_pixels':1,'tolerance':plan['tolerance'],'crop':[v/d for v,d in zip(box(plan,i),[w,h,w,h])]} for i in plan['positions']]

def public(plan):
    path,w,h=image_info(plan);qs=crop_queries(plan,w,h);out=[]
    for i in range(0,len(qs),8):out.append(measure_color_regions_batch(path,qs[i:i+8]))
    return out

def normalize_public(plan,batches):
    rows=[];start,_=plan['span'];a,b=(1,3) if plan['axis']=='columns' else (0,2)
    for i,r in zip(plan['positions'],[r for batch in batches for r in batch['results']],strict=True):
        assert r['region']['box_pixels']==box(plan,i), (i,r['region'],box(plan,i))
        if r['status']=='component_cap':runs=[];complete=False
        else:
            assert r['status'] in ('measured','no_match') and r['regions_complete']
            runs=[];complete=True
            for region in r['regions']:
                pair=[start+region['box_pixels'][a],start+region['box_pixels'][b]];assert region['pixels']==pair[1]-pair[0]
                runs.append(pair)
            runs.sort()
        rows.append(dict(index=i,matched_pixels=r['matched_pixels'],run_count=r['components'],runs_complete=complete,runs=runs))
    return rows

def project(plan,rgb):
    h,w=rgb.shape[:2];target=np.array([int(plan['color'][i:i+2],16) for i in (1,3,5)],dtype=np.uint8);s,e=plan['span'];out=[]
    for i in plan['positions']:
        line=rgb[s:e,i,:] if plan['axis']=='columns' else rgb[i,s:e,:]
        mask=np.all(np.abs(line.astype(np.int16)-target.astype(np.int16))<=plan["tolerance"],axis=1)
        edges=np.flatnonzero(np.diff(np.r_[False,mask,False]))+s
        n=len(edges)//2;complete=n<=128
        out.append(dict(index=i,matched_pixels=int(mask.sum()),run_count=n,runs_complete=complete,runs=edges.reshape(-1,2).tolist() if complete else []))
    return dict(image_size=[w,h],coordinate_frame='decoded-image-pixel-edges',color_space='decoded-rgb8',alpha_canvas='#ffffff',color=plan['color'],tolerance=plan['tolerance'],axis=plan['axis'],positions=plan['positions'],span=plan['span'],status='measured',exif_applied=False,strips=out)

def prototype(plan):
    path,w,h=image_info(plan)
    return measure_color_runs(path, **{k:plan[k] for k in ('color','axis','positions','span','tolerance')})

def direct(plan):
    path,_,_=image_info(plan)
    with Image.open(path) as im:rgb=np.asarray(im.convert('RGB'))
    return project(plan,rgb)

def expected(plan):
    src=oracle['plans'][plan['id']];return [{**r,'runs_complete':r['run_count']<=128,'runs':r['runs'] if r['run_count']<=128 else []} for r in src]

def measure_full_projection(plan):
    path,w,h=image_info(plan);s,e=plan['span'];mi,ma=min(plan['positions']),max(plan['positions'])
    rec=[mi,s,ma+1,e] if plan['axis']=='columns' else [s,mi,e,ma+1]
    r=measure_color_regions(path,plan['color'],tolerance=plan['tolerance'],crop=[v/d for v,d in zip(rec,[w,h,w,h])])
    assert r['region']['box_pixels']==rec
    if not r['regions_complete']:return {'status':r['status'],'strip_count':len(plan['positions']),'complete_bbox_projection':False,'exact_strips':None,'components':r['components']}
    exact=0;preds=[]
    for i,truth in zip(plan['positions'],oracle['plans'][plan['id']],strict=True):
        intervals=[]
        for rr in r['regions']:
            x,y,X,Y=[v+off for v,off in zip(rr['box_pixels'],[rec[0],rec[1],rec[0],rec[1]])]
            if plan['axis']=='columns' and x<=i<X:intervals.append([y,Y])
            if plan['axis']=='rows' and y<=i<Y:intervals.append([x,X])
        union=[]
        for a,b in sorted(intervals):
            if union and a<=union[-1][1]:union[-1][1]=max(union[-1][1],b)
            else:union.append([a,b])
        exact+=union==truth['runs'];preds.append({'index':i,'bbox_projection':union,'exact':union==truth['runs']})
    return {'status':r['status'],'strip_count':len(plan['positions']),'complete_bbox_projection':True,'exact_strips':exact,'components':r['components'],'predictions':preds}

def decode_count(fn,plan):
    orig=native.load_measured_source;calls=[]
    def observed(*a,**kw):calls.append(1);return orig(*a,**kw)
    native.load_measured_source=observed
    try:fn(plan)
    finally:native.load_measured_source=orig
    return len(calls)

methods={'A1':public,'A2':public,'B':prototype,'C':direct}

def time_rounds(plan):
    for fn in methods.values():fn(plan)
    times={n:[] for n in methods};order=tuple(methods)
    for round in range(7):
        for name in order[round%4:]+order[:round%4]:
            t=time.perf_counter_ns();methods[name](plan);times[name].append((time.perf_counter_ns()-t)/1e6)
    med={n:statistics.median(x) for n,x in times.items()};a=(med['A1']+med['A2'])/2
    return {'rounds_ms':times,'median_ms':med,'relative_decrease_vs_AA':1-med['B']/a,'AA_variation':abs(med['A1']-med['A2'])/a}

results={}
tol=json.loads(Path('tolerance-freeze.json').read_text());assert tol['base_freeze_sha256']==oracle['freeze_sha256'];oracle['plans'].update(json.loads(Path('tolerance-oracle.json').read_text()))
for plan in f['plans'] + tol['plans']:
    baseline=public(plan);candidate=prototype(plan);simple=direct(plan);truth=expected(plan)
    assert normalize_public(plan,baseline)==truth,(plan['id'],'existing public baseline vs oracle')
    assert candidate['strips']==truth and simple==candidate,(plan['id'],'prototype/direct vs oracle')
    bytes_a=sum(compact(b) for b in baseline);bytes_b=compact(candidate)
    row=dict(public_batches=len(baseline),public_decodes=decode_count(public,plan),prototype_decodes=decode_count(prototype,plan),public_compact_bytes=bytes_a,prototype_compact_bytes=bytes_b,byte_reduction=1-bytes_b/bytes_a,all_strips_exact=True,full_roi_box_projection=measure_full_projection(plan),candidate=candidate)
    if plan.get('primary') or plan['id']=='bulma-tiny':row['timing']=time_rounds(plan)
    results[plan['id']]=row;Path('product-results.json').write_text(json.dumps(results,separators=(',',':'))+'\n')
    print(plan['id'],len(truth),'bytes',bytes_a,bytes_b,'decodes',row['public_decodes'],row['prototype_decodes'],'full ROI bbox strips',row['full_roi_box_projection']['exact_strips'],'time',row.get('timing',{}).get('median_ms'),flush=True)
