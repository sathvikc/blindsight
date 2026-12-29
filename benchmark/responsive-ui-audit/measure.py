from pathlib import Path
import json,hashlib,math
import numpy as np
import cv2
from PIL import Image
from blindsight import locate_image,compare_images,measure_viewport_overlap,find_occurrences,map_region
cv2.setNumThreads(1)
freeze=json.load(open('freeze.json'));cases={x['id']:x for x in freeze['cases']}
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
for c in [*cases.values(),freeze['negative']]:assert sha(c['id']+'.png')==c['sha256']

def rgb(id):
 with Image.open(id+'.png') as im:return np.asarray(im.convert('RGB')).copy()

def exact_mask(a,b):
 diff=np.any(a!=b,axis=2);y,x=np.nonzero(diff)
 return {'changed_pixels':int(diff.sum()),'actual_box':[int(x.min()),int(y.min()),int(x.max()+1),int(y.max()+1)] if len(x) else None},diff

def box_px(box,w,h):return [max(0,math.floor(box[0]*w)),max(0,math.floor(box[1]*h)),min(w,math.ceil(box[2]*w)),min(h,math.ceil(box[3]*h))]

def exact_boxes(patch,ref):
 h,w=patch.shape[:2];rh,rw=ref.shape[:2];rows,cols=rh-h+1,rw-w+1
 if rows<=0 or cols<=0:return []
 # Every exact match must satisfy all these pixel anchors; verify surviving complete arrays.
 mask=np.ones((rows,cols),bool)
 for y in np.linspace(0,h-1,5,dtype=int):
  for x in np.linspace(0,w-1,5,dtype=int):
   mask &= np.all(ref[y:y+rows,x:x+cols]==patch[y,x],axis=2)
 out=[]
 for y,x in zip(*np.nonzero(mask)):
  if np.array_equal(ref[y:y+h,x:x+w],patch):out.append([int(x),int(y),int(x+w),int(y+h)])
 return out

def main():
 base=rgb('wide');w,h=cases['wide']['viewport'];rows=[]
 for id in ('identical','recolor','hide-label','move','scroll','narrow','unrelated'):
  q=rgb(id);row={'case':id,'location':locate_image(id+'.png','wide.png'),'comparison':compare_images(id+'.png','wide.png'),'viewport_overlap':measure_viewport_overlap('wide.png',id+'.png')}
  if id in ('identical','recolor','hide-label','move'):
   raw,mask=exact_mask(base,q);matched=np.zeros(mask.shape,bool)
   comp=row['comparison'];boxes=[]
   if comp['status']=='compared':
    for r in comp['regions']:
     b=box_px(r['query_bbox'],w,h);boxes.append(b);matched[b[1]:b[3],b[0]:b[2]]=True
   raw.update(returned_boxes=boxes,covered_changed_pixels=int((matched&mask).sum()),covered_total_pixels=int(matched.sum()),changed_recall=float((matched&mask).sum()/mask.sum()) if mask.any() else None)
   expected=cases['wide']['targets'][0]['box'];target=cases[id]['targets'][0]['box'];union=[min(expected[0],target[0]),min(expected[1],target[1]),max(expected[2],target[2]),max(expected[3],target[3])]
   outside=mask.copy();outside[union[1]:union[3],union[0]:union[2]]=False;raw['changed_outside_target_union']=int(outside.sum());raw['dom_union']=union
   if comp['status']=='compared' and comp['regions']:
    raw['first_region_mapping']=map_region(comp,comp['regions'][0]['query_bbox'])
   row['direct_oracle']=raw
  if id=='scroll':
   offset=cases[id]['scroll'][1]-cases['wide']['scroll'][1];a=base[offset:];b=q[:len(a)];oracle,mask=exact_mask(a,b);row['scroll_oracle']={'dom_offset':offset,'same_rgb_pixels':int(mask.size-mask.sum()),'overlap_pixels':int(mask.size),**oracle}
  rows.append(row);print(id,[(k,row[k]['status'],row[k].get('reason'),row[k].get('region_count'),row[k].get('offset')) for k in ('location','comparison','viewport_overlap')],row.get('direct_oracle',{}).get('changed_recall'),flush=True)
 patches=[]
 for i,t in enumerate(cases['wide']['targets']):
  x0,y0,x1,y1=t['box'];patch=base[y0:y1,x0:x1];p=f'patch-{i}.png';Image.fromarray(patch).save(p)
  for id in ('wide','scroll','narrow','unrelated'):
   ref=rgb(id);actual=exact_boxes(patch,ref);r=find_occurrences(p,id+'.png');loc=locate_image(p,id+'.png');matches=[m['box_pixels'] for m in r.get('matches',[])]
   box=cases[id]['targets'][i]['box'] if id in cases else None
   # Compare the returned patch position to the actual known authored element, not identity.
   target_origin_match=bool(box and any(abs(b[0]-box[0])<=1 and abs(b[1]-box[1])<=1 for b in matches))
   actual_target_exact=bool(box and box in actual)
   patches.append(dict(target=t['text'],reference=id,dom_box=box,exact_boxes=actual,actual_target_exact=actual_target_exact,occurrences=r,location=loc,occurrence_near_dom_origin=target_origin_match))
   print(t['text'],id,'exact',len(actual),'occ',r['status'],len(matches),'near DOM',target_origin_match,'loc',loc['status'],flush=True)
 Path('results.json').write_text(json.dumps({'comparisons':rows,'patches':patches},indent=2)+'\n')
if __name__=='__main__':main()
