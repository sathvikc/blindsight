import hashlib,json,subprocess,time,statistics
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage
import cv2
from blindsight import compare_images,locate_image,measure_viewport_overlap
cv2.setNumThreads(1)
freeze=json.load(open('freeze.json'));cases={x['id']:x for x in freeze['cases']};sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
for c in cases.values():assert sha(c['id']+'.png')==c['sha256']
assert sha('unrelated.png')==freeze['negative']['sha256'];plan=json.load(open('alpha_plan.json'));assert sha('alpha_plan.json')=='f4264a13863bb2bccc727de93826893ca3a79f1ed4af5e402230c40c71537362'
roi=cases['base']['target']['box']
def load(id,mode='RGB'):
 with Image.open(id+'.png') as im:return np.asarray(im.convert(mode)).copy()
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def component(mask,offset=(0,0)):
 labels,n=ndimage.label(mask,structure=np.ones((3,3),np.uint8));counts=np.bincount(labels.ravel());out=[]
 for i,s in enumerate(ndimage.find_objects(labels),1):
  yy,xx=s;out.append([xx.start+offset[0],yy.start+offset[1],xx.stop+offset[0],yy.stop+offset[1],int(counts[i])])
 ncv,_,stats,_=cv2.connectedComponentsWithStats(mask.astype(np.uint8),connectivity=8)
 cv=[[int(x+offset[0]),int(y+offset[1]),int(x+w+offset[0]),int(y+h+offset[1]),int(a)] for x,y,w,h,a in stats[1:]]
 key=lambda r:(r[1],r[0],r[3],r[2],r[4]);out.sort(key=key);cv.sort(key=key);assert out==cv and len(out)==n==ncv-1
 return {'changed_pixels':int(mask.sum()),'fraction':float(mask.mean()),'component_count':n,'components_sha256':digest(out),'component_boxes_original':out if len(out)<=128 else [],'boxes_complete':len(out)<=128}
def mask(a,b):
 if a.shape!=b.shape:raise ValueError('different dimensions or channels: explicit raster contract required')
 return np.any(a!=b,axis=2)
def magick(id):
 p=subprocess.run(['magick','compare','-metric','AE','-fuzz','0','base.png',id+'.png','null:'],capture_output=True,text=True);assert p.returncode in (0,1),p.stderr
 n=int(p.stderr.split()[0]);subprocess.run(['magick','base.png',id+'.png','-compose','difference','-composite','-channel','RGB','-separate','+channel','-evaluate-sequence','max','-threshold','0','magick-mask.png'],check=True)
 with Image.open('magick-mask.png') as im:return n,np.asarray(im.convert('L'))!=0

def alpha_controls(base):
 opaque=np.concatenate([base,np.full((*base.shape[:2],1),255,np.uint8)],axis=2);Image.fromarray(opaque).save('opaque-rgba.png');x,y=plan['pixel'];versions={}
 for id in ('hidden_a','hidden_b','partial'):
  a=opaque.copy();a[y,x]=plan[id];versions[id]=a;Image.fromarray(a).save(id+'.png')
 pairs=[('rgb-vs-opaque-rgba',opaque,load('opaque-rgba','RGBA')),('hidden-rgb',versions['hidden_a'],versions['hidden_b']),('alpha-opacity',versions['hidden_b'],versions['partial'])];rows=[]
 for id,a,b in pairs:
  row={'case':id,'raw_rgba_changed':int(mask(a,b).sum()),'native_opaque_rgb_policy_eligible':bool(np.all(a[...,3]==255) and np.all(b[...,3]==255))}
  for matte in (0,255):
   def composite(z):return np.asarray(Image.alpha_composite(Image.new('RGBA',(z.shape[1],z.shape[0]),(matte,matte,matte,255)),Image.fromarray(z)).convert('RGB'))
   row['black_canvas_changed' if matte==0 else 'white_canvas_changed']=int(mask(composite(a),composite(b)).sum())
  rows.append(row)
 return rows

def main():
 base=load('base');r=[]
 for id in ('equal','character','one-pixel-line','focused','different-size','unrelated'):
  q=load(id);row={'case':id,'shape':[q.shape[1],q.shape[0]],'location':locate_image(id+'.png','base.png'),'salient':compare_images(id+'.png','base.png'),'overlap':measure_viewport_overlap('base.png',id+'.png')}
  if q.shape==base.shape:
   changed=mask(base,q);n,independent=magick(id);assert n==int(changed.sum()) and np.array_equal(changed,independent)
   x0,y0,x1,y1=roi;row['full']=component(changed);row['roi']=component(changed[y0:y1,x0:x1],(x0,y0));row['magick_ae']=n;row['mask_sha256']=hashlib.sha256(changed.astype(np.uint8).tobytes()).hexdigest()
   row['roi_pixels']=(x1-x0)*(y1-y0);row['full_sha256']=sha(id+'.png')
  else:row['exact_contract']='incompatible_dimensions';assert id=='different-size'
  print(id,row['salient']['status'],row['salient'].get('reason'),row['salient'].get('region_count'),row.get('full',{}).get('changed_pixels'),row.get('full',{}).get('component_count'),row.get('roi',{}).get('changed_pixels'),flush=True);r.append(row)
 alpha=alpha_controls(base);print(alpha,flush=True)
 Path('proof.json').write_text(json.dumps({'cases':r,'alpha_controls':alpha,'alpha_files':{id:sha(id+'.png') for id in ('opaque-rgba','hidden_a','hidden_b','partial')},'magick_version':subprocess.run(['magick','-version'],capture_output=True,text=True,check=True).stdout.splitlines()[0]},indent=2)+'\n')
if __name__=='__main__':main()
