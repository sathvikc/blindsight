"""Source-aware exact ink witness. No raster-only topology inference."""
import hashlib,json,os,subprocess,sys
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage
from blindsight import compare_pixel_changes
freeze=json.load(open('freeze.json'));sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();digest=lambda v:hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':')).encode()).hexdigest()
for f in freeze['files']:assert sha(f['path'])==f['sha256']
def rgb(id):
 with Image.open(id+'.png') as im:return np.asarray(im.convert('RGB')).copy()
def mask(a,b):return np.any(a!=b,axis=2)
def bbox(m):
 y,x=np.nonzero(m);return [int(x.min()),int(y.min()),int(x.max()+1),int(y.max()+1)] if len(x) else None

def witness(edge,width,observed):
 full=rgb(f'full-{width}');removed=rgb(f'without-{edge}-{width}');only=rgb(f'only-{edge}-{width}');actual=rgb(observed)
 if actual.shape!=full.shape:return {'edge':edge,'observed':observed,'status':'incompatible_dimensions'}
 contribution=mask(full,removed);unambiguous=contribution & np.all(removed==255,axis=2) & np.all(full==only,axis=2) & np.any(only!=255,axis=2)
 assert unambiguous.any();preserved=unambiguous & ~mask(actual,full);deleted=unambiguous & ~mask(actual,removed);other=unambiguous & ~(preserved|deleted);assert not (preserved&deleted).any() and preserved.sum()+deleted.sum()+other.sum()==unambiguous.sum()
 return dict(edge=edge,observed=observed,status='measured_source_witness',source_visible_contribution_pixels=int(contribution.sum()),unambiguous_pixels=int(unambiguous.sum()),overlap_or_composite_excluded=int(contribution.sum()-unambiguous.sum()),preserved=int(preserved.sum()),deletion_like=int(deleted.sum()),other=int(other.sum()),changed_witness_box=bbox(unambiguous&~preserved),source_witness_box=bbox(unambiguous),mask_sha256=hashlib.sha256(unambiguous.astype(np.uint8).tobytes()).hexdigest())

def exact(first,second):
 a,b=rgb(first),rgb(second);r=compare_pixel_changes(first+'.png',second+'.png')
 if a.shape!=b.shape:assert r['reason']=='different_dimensions';return dict(first=first,second=second,result=r)
 m=mask(a,b);labels,n=ndimage.label(m,structure=np.ones((3,3),np.uint8));counts=np.bincount(labels.ravel());h,w=m.shape;regions=[]
 for i,s in enumerate(ndimage.find_objects(labels),1):
  yy,xx=s;regions.append(dict(box_pixels=[xx.start,yy.start,xx.stop,yy.stop],pixels=int(counts[i]),bbox=[xx.start/w,yy.start/h,xx.stop/w,yy.stop/h]))
 regions.sort(key=lambda x:(x['box_pixels'][1],x['box_pixels'][0],x['box_pixels'][3],x['box_pixels'][2],x['pixels']))
 assert r['changed_pixels']==int(m.sum()) and r['components']==n and r['changed_fraction']==float(m.mean()) and r['regions']==(regions if n<=128 else [])
 return dict(first=first,second=second,result=r,direct_mask_sha256=hashlib.sha256(m.astype(np.uint8).tobytes()).hexdigest())

def cli(a,b):return json.loads(subprocess.run([sys.executable,'-m','blindsight',a+'.png','--compare-pixels-to',b+'.png','-f','json'],capture_output=True,text=True,check=True,timeout=60).stdout)
def mcp(a,b):
 req=[{'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':'2025-06-18','capabilities':{},'clientInfo':{'name':'source-path-replay','version':'1'}}},{'jsonrpc':'2.0','method':'notifications/initialized'},{'jsonrpc':'2.0','id':2,'method':'tools/call','params':{'name':'compare_pixel_changes','arguments':{'first':a+'.png','second':b+'.png','format':'json'}}}]
 out=subprocess.run([sys.executable,'-m','blindsight.mcp_server'],input=''.join(json.dumps(x)+'\n' for x in req),capture_output=True,text=True,check=True,timeout=60,env={**os.environ,'BLINDSIGHT_MCP_JSON_ONLY':'1'}).stdout;r=json.loads(out.splitlines()[-1])['result'];assert not r['isError'] and r['structuredContent']==json.loads(r['content'][0]['text']);return r['structuredContent']

rows=[]
for edge in ('edge1','edge6','edge9'):
 for target in ('full-1344','without-edge6-1344','occluded-edge1-1344','blank-1344','unrelated'):
  r=witness(edge,1344,target);rows.append(r);print(edge,target,r.get('unambiguous_pixels'),r.get('preserved'),r.get('deletion_like'),r.get('other'),flush=True)
for target in ('full-672','published-672'):
 r=witness('edge1',672,target);rows.append(r);print('edge1',target,r.get('unambiguous_pixels'),r.get('preserved'),r.get('deletion_like'),r.get('other'),flush=True)
comparisons=[exact('full-1344',x) for x in ('full-1344','without-edge6-1344','occluded-edge1-1344','blank-1344','unrelated')]+[exact('full-672','published-672')]
transport=[]
for c in comparisons:
 a,b=c['first'],c['second'];r=c['result'];assert cli(a,b)==mcp(a,b)==r;transport.append(dict(first=a,second=b,sha256=digest(r),all_exact=True));print(a,b,r['status'],r['changed_pixels'],r['components'],flush=True)
Path('proof.json').write_text(json.dumps({'witnesses':rows,'exact_comparisons':comparisons,'transport':transport},indent=2)+'\n')
