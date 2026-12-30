from pathlib import Path
import sys,json,hashlib,os,tempfile
from PIL import Image
import numpy as np
from scipy import ndimage
T=os.environ['BLINDSIGHT_COLOR_TARGET'];sys.path.insert(0,T)
import blindsight
from blindsight import color_regions as C
P=Path(__file__).resolve().parent;ROOT=P.parent;F=json.loads((P/'frozen-cases.json').read_text());D=lambda x:hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':')).encode()).hexdigest();H=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();out=[];orig_header=C._native_header_reason
assert Path(blindsight.__file__).resolve().is_relative_to(Path(T).resolve())
for q in F['cases']:
 p=ROOT/q['source'];assert H(p)==q['source_sha'];W,Hh=q['size'];x,y,X,Y=q['box'];box=q['box'];n=[x/W,y/Hh,X/W,Y/Hh];assert list(C._crop_box(n,W,Hh))==box
 queries=[dict(color=c,crop=n) for c in q['colors']];strips=[y,(y+Y)//2,Y-1];points=[[x,y],[(x+X)//2,(y+Y)//2],[X-1,Y-1]]
 old={'palette':blindsight.measure_color_palette(p,crop=n),'region':blindsight.measure_color_regions(p,q['colors'][0],crop=n),'batch':blindsight.measure_color_regions_batch(p,queries),'whole_palette':blindsight.measure_color_palette(p),'runs':blindsight.measure_color_runs(p,q['colors'][0],axis='rows',positions=strips,span=[x,X]),'connectivity':blindsight.measure_color_connectivity(p,q['colors'][0],points=points)}
 assert all(old[s]['reason']=='input_cap' for s in ('palette','region','whole_palette','runs','connectivity'));assert all(z['reason']=='input_cap' for z in old['batch']['results'])
 with Image.open(p) as im:arr=np.asarray(im.crop(box).convert('RGB'))
 vals,cnts=np.unique((arr[:,:,0].astype(np.uint32)<<16)|(arr[:,:,1].astype(np.uint32)<<8)|arr[:,:,2],return_counts=True);order=np.lexsort((vals,-cnts));k=min(16,len(vals));hist=[{'color':f'#{int(vals[i]):06x}','pixels':int(cnts[i])} for i in order[:k]]
 independent=[]
 for c in q['colors']:
  rgb=tuple(bytes.fromhex(c[1:]));mask=np.all(arr==rgb,axis=2); lab,num=ndimage.label(mask,structure=np.ones((3,3),np.uint8));counts=np.bincount(lab.ravel())[1:]; boxes=[]
  if num<=128:
   for count,sl in zip(counts,ndimage.find_objects(lab)):
    a,b=sl; boxes.append({'box_pixels':[b.start,a.start,b.stop,a.stop],'pixels':int(count),'bbox':[b.start/arr.shape[1],a.start/arr.shape[0],b.stop/arr.shape[1],a.stop/arr.shape[0]]})
   boxes.sort(key=lambda b:(b['box_pixels'][1],b['box_pixels'][0],b['box_pixels'][3],b['box_pixels'][2],b['pixels']))
  independent.append({'color':c,'matched_pixels':int(mask.sum()),'matched_fraction':float(mask.sum()/mask.size),'components':num,'eligible_components':num,'regions_complete':num<=128,'regions':boxes})
 with tempfile.TemporaryDirectory(prefix='blindsight-4k-color-oracle-') as d:
  crop=Path(d)/'roi.png';Image.fromarray(arr).save(crop); manual={'palette':blindsight.measure_color_palette(crop),'region':blindsight.measure_color_regions(crop,q['colors'][0]),'batch':blindsight.measure_color_regions_batch(crop,[dict(color=c) for c in q['colors']]),'runs':blindsight.measure_color_runs(crop,q['colors'][0],axis='rows',positions=[a-y for a in strips],span=[0,X-x]),'connectivity':blindsight.measure_color_connectivity(crop,q['colors'][0],points=[[a-x,b-y] for a,b in points]),'export_bytes':crop.stat().st_size}
 # Read-only scratch: change only native source header cap in this process; all planned source/ROI/format already bounded. No product change or claim of safe implementation.
 C._native_header_reason=lambda im,**kw:orig_header(im,max_pixels=9_000_000)
 try:
  alt={'palette':blindsight.measure_color_palette(p,crop=n),'region':blindsight.measure_color_regions(p,q['colors'][0],crop=n),'batch':blindsight.measure_color_regions_batch(p,queries)}
 finally:C._native_header_reason=orig_header
 def deprov(a):return {k:(v if k!='coordinate_frame' else 'decoded-image-pixel-edges') for k,v in a.items() if k!='region'}
 for s in ('palette','region'):
  assert deprov(alt[s])==manual[s],(q['id'],s);assert alt[s]['region']=={'original_width':W,'original_height':Hh,'box_pixels':box}
 assert [deprov(z) for z in alt['batch']['results']]==manual['batch']['results'];assert all(z['region']=={'original_width':W,'original_height':Hh,'box_pixels':box} for z in alt['batch']['results']);l=alt['palette'];assert l['colors']==hist and l['measured_pixels']==arr.shape[0]*arr.shape[1] and l['distinct_colors']==len(vals) and l['omitted_pixels']==int(cnts[order[k:]].sum()) and l['omitted_colors']==len(vals)-k
 for z,e in zip(alt['batch']['results'],independent):
  assert all(z[k]==v for k,v in e.items()),(q['id'],e,z)
 out.append({'id':q['id'],'current':old,'manual':manual,'scratch':alt,'independent':independent,'roi_rgb_sha':hashlib.sha256(arr.tobytes()).hexdigest(),'direct_roi_size':[arr.shape[1],arr.shape[0]],'native_result_digests':{k:D(v) for k,v in alt.items()}});print(q['id'],box,'all current refused;',[(e['color'],e['matched_pixels'],e['components']) for e in independent], 'manual exact',flush=True)
(P/'baseline.json').write_text(json.dumps(out,indent=2)+'\n')
