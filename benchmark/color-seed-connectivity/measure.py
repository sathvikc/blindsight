"""Read-only strongest baseline, ordinary local labels and bounded seed projection."""
import hashlib,json,statistics,time
from pathlib import Path
import cv2,numpy as np
from PIL import Image
from blindsight import measure_color_regions,measure_color_runs
from blindsight import color_regions as native

cv2.setNumThreads(1)
f=json.loads(Path('freeze.json').read_text());truth=json.loads(Path('oracle.json').read_text())
assert truth['freeze_sha256']==hashlib.sha256(Path('freeze.json').read_bytes()).hexdigest()
def compact(x):return len(json.dumps(x,separators=(',',':')).encode())
def path(p):return Path('rasters',p['source']+'.png')
def size(p):return f['rasters'][str(path(p))]['size']
def channels(p):return tuple(bytes.fromhex(p['color'][1:]))
def base(p,w,h):
    return {'status':'measured','image_size':[w,h],'coordinate_frame':'decoded-image-pixel-edges',
            'color_space':'decoded-rgb8','alpha_canvas':'#ffffff','exif_applied':False,
            'connectivity':8,'color':p['color'],'tolerance':p['tolerance'],'points':p['points']}
def geometry(labels,points,stats=None):
    h,w=labels.shape;ids={};seeds=[]
    for x,y in points:
        label=int(labels[y,x])
        if label and label not in ids:ids[label]=len(ids)+1
        seeds.append({'point':[x,y],'matches_color':label!=0,'group':ids.get(label)})
    group=[]
    for label,g in ids.items():
        if stats is None:
            yy,xx=np.where(labels==label)
            gbox=[int(xx.min()),int(yy.min()),int(xx.max()+1),int(yy.max()+1)];count=len(yy)
        else:
            x,y,W,H,count=map(int,stats[label]);gbox=[x,y,x+W,y+H]
        group.append({'group':g,'matched_pixels':count,'box_pixels':gbox})
    return {'seeds':seeds,'groups':group}
def prototype(p):
    (w,h),rgb,reason,_=native._load_native_rgb(path(p));assert reason is None
    mask=native._color_mask(rgb,channels(p),p['tolerance'])
    _,labels=cv2.connectedComponentsWithAlgorithm(mask,8,cv2.CV_32S,cv2.CCL_SAUF)
    # Match existing region slabs and selected ID bounds without returning any unrelated region.
    labels_by_point=[int(labels[y,x]) for x,y in p['points']]
    ids={}
    for label in labels_by_point:
        if label and label not in ids:ids[label]=len(ids)+1
    seeds=[{'point':pt,'matches_color':label!=0,'group':ids.get(label)} for pt,label in zip(p['points'],labels_by_point)]
    n=len(ids);group=[]
    if n:
        counts=np.bincount(labels.ravel())
        lut=np.zeros(counts.size,np.int32)
        for label,g in ids.items():lut[label]=g
        left=np.full(n,w,np.int32);right=np.zeros(n,np.int32);top=np.full(n,h,np.int32);bottom=np.zeros(n,np.int32)
        for y0 in range(0,h,128):
            slab=lut[labels[y0:y0+128]]
            yy,xx=np.nonzero(slab);idx=slab[yy,xx]-1
            np.minimum.at(left,idx,xx);np.maximum.at(right,idx,xx+1)
            np.minimum.at(top,idx,yy+y0);np.maximum.at(bottom,idx,yy+y0+1)
        group=[{'group':g,'matched_pixels':int(counts[label]),'box_pixels':[int(v[g-1]) for v in (left,top,right,bottom)]}
               for label,g in ids.items()]
    return {**base(p,w,h),'seeds':seeds,'groups':group}
def direct(p):
    with Image.open(path(p)) as im:rgb=np.asarray(im.convert('RGB'))
    target=np.array(channels(p),dtype=np.int16)
    mask=(np.abs(rgb.astype(np.int16)-target)<=p['tolerance']).all(axis=2).astype(np.uint8)
    _,labels,stats,_=cv2.connectedComponentsWithStatsWithAlgorithm(mask,8,cv2.CV_32S,cv2.CCL_GRANA)
    w,h=size(p)
    return {**base(p,w,h),**geometry(labels,p['points'],stats)}
def run_query(p,positions,span=None):
    return measure_color_runs(path(p),p['color'],axis='rows',positions=positions,span=span,tolerance=p['tolerance'])
def old_baseline(p):
    w,h=size(p);region=measure_color_regions(path(p),p['color'],tolerance=p['tolerance'])
    ys=list(dict.fromkeys(y for x,y in p['points']))
    xmin=min(x for x,y in p['points']);xmax=max(x for x,y in p['points'])
    runs=run_query(p,ys,[xmin,xmax+1])
    responses=[region,runs];lookup={s['index']:s for s in runs['strips']};seeds=[]
    for pt in p['points']:
        x,y=pt;s=lookup[y]
        if not s['runs_complete']:
            one=run_query(p,[y],[x,x+1]);responses.append(one);s=one['strips'][0]
        matches=any(a<=x<b for a,b in s['runs'])
        plausible=[i for i,r in enumerate(region['regions']) if (r['box_pixels'][0]<=x<r['box_pixels'][2] and r['box_pixels'][1]<=y<r['box_pixels'][3])] if matches else []
        seeds.append({'point':pt,'matches_color':matches,'possible_region_indices':plausible,
                      'resolved_region_index':plausible[0] if len(plausible)==1 and region['regions_complete'] else None})
    return {'seeds':seeds,'region_status':region['status'],'total_components':region['components'],'region_count':len(region['regions']),
            'calls':len(responses),'compact_bytes':sum(compact(r) for r in responses),'region':region,'point_runs':responses[1:]}
def full_reconstruction(p):
    w,h=size(p);mask=np.zeros((h,w),np.uint8)
    bytes_=calls=0;capped=[]
    for i in range(0,h,32):
        r=run_query(p,list(range(i,min(i+32,h))));bytes_+=compact(r);calls+=1
        for s in r['strips']:
            y=s['index']
            if not s['runs_complete']:capped.append(y);continue
            for a,b in s['runs']:mask[y,a:b]=1
    # A 256-pixel span has at most128 runs, even if alternating.
    for x in range(0,w,256):
        for i in range(0,len(capped),32):
            r=run_query(p,capped[i:i+32],[x,min(x+256,w)]);bytes_+=compact(r);calls+=1
            for s in r['strips']:
                assert s['runs_complete']
                for a,b in s['runs']:mask[s['index'],a:b]=1
    _,labels=cv2.connectedComponents(mask,connectivity=8)
    return {'calls':calls,'compact_bytes':bytes_,'capped_rows':len(capped),'mask_sha256':hashlib.sha256(mask.tobytes()).hexdigest(),
            'projection':geometry(labels,p['points'])}
def time_rounds(p):
    methods={'old_A1':old_baseline,'old_A2':old_baseline,'prototype':prototype,'direct':direct}
    for fn in methods.values():fn(p)
    d={n:[] for n in methods};order=tuple(methods)
    for i in range(5):
        for n in order[i%4:]+order[:i%4]:
            t=time.perf_counter_ns();methods[n](p);d[n].append((time.perf_counter_ns()-t)/1e6)
    return {'rounds_ms':d,'median_ms':{n:statistics.median(v) for n,v in d.items()}}
out={}
for p in f['plans']:
    oracle=truth['plans'][p['id']]
    a=old_baseline(p);b=prototype(p);c=direct(p)
    assert {k:b[k] for k in ('seeds','groups')}==oracle and c==b
    assert [s['matches_color'] for s in a['seeds']]==[s['matches_color'] for s in oracle['seeds']]
    G={g['group']:g for g in oracle['groups']}
    for prev,new in zip(a['seeds'],oracle['seeds']):
        i=prev['resolved_region_index']
        if i is not None:
            region=a['region']['regions'][i];g=G[new['group']]
            assert region['pixels']==g['matched_pixels'] and region['box_pixels']==g['box_pixels']
    matched=sum(s['matches_color'] for s in a['seeds']);unresolved=sum(s['matches_color'] and s['resolved_region_index'] is None for s in a['seeds'])
    r=full_reconstruction(p);assert r['projection']==oracle
    # Verify every reconstructed raw byte mask, not just selected groups.
    with Image.open(path(p)) as im:rgb=np.asarray(im.convert('RGB'))
    target=np.array(channels(p),np.int16)
    exact=(np.abs(rgb.astype(np.int16)-target)<=p['tolerance']).all(axis=2).astype(np.uint8)
    assert r['mask_sha256']==hashlib.sha256(exact.tobytes()).hexdigest()
    row={'matched':matched,'unresolved':unresolved,'groups':len(oracle['groups']),'total_components':a['total_components'],
         'prior_status':a['region_status'],'prior_calls':a['calls'],'prior_bytes':a['compact_bytes'],
         'full_scan_calls':r['calls'],'full_scan_bytes':r['compact_bytes'],'full_scan_capped_rows':r['capped_rows'],
         'prototype_bytes':compact(b),'all_exact':True,'old_membership':a['seeds'],'candidate':b,'full_scan_mask_sha256':r['mask_sha256']}
    if p['kind']=='real' and p['id'] in ('maze-gray','mtr-purple','trace-1','land-white','mask-brown'):
        row['timing']=time_rounds(p)
    out[p['id']]=row;Path('results.json').write_text(json.dumps(out,separators=(',',':'))+'\n')
    print(p['id'],'match/unresolved',matched,unresolved,'total comp',a['total_components'],'old bytes',a['compact_bytes'],'full scan',r['calls'],r['compact_bytes'],'prototype bytes',compact(b),flush=True)
