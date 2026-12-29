from __future__ import annotations
import hashlib,json,struct,zlib,os,subprocess,sys
from pathlib import Path
import cv2
import numpy as np
from PIL import Image
from scipy import ndimage
from blindsight import compare_pixel_changes,measure_color_regions_batch,extract
cv2.setNumThreads(1)
freeze=json.load(open('freeze.json'));sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();digest=lambda d:hashlib.sha256(json.dumps(d,sort_keys=True,separators=(',',':')).encode()).hexdigest()
files={f['id']:f for f in freeze['files']}
for f in files.values():assert sha(f['path'])==f['sha256']

def read(id):
    path=files[id]['path'];raw=Path(path).read_bytes();chunks={};i=8
    while i<len(raw):
        n=struct.unpack('>I',raw[i:i+4])[0];t=raw[i+4:i+8];data=raw[i+8:i+8+n];crc=struct.unpack('>I',raw[i+8+n:i+12+n])[0];assert crc==zlib.crc32(t+data)&0xffffffff;chunks.setdefault(t,[]).append(data);i+=12+n
    assert raw[24]==8 and not any(t in chunks for t in (b'iCCP',b'gAMA',b'cHRM',b'acTL'))
    with Image.open(path) as im:
        result=np.asarray(im.convert('RGBA')).copy()
        if im.mode=='P':
            palette=np.frombuffer(chunks[b'PLTE'][0],dtype=np.uint8).reshape(-1,3);alpha=np.full(len(palette),255,np.uint8);trns=chunks[b'tRNS'][0];alpha[:len(trns)]=np.frombuffer(trns,np.uint8);lut=np.column_stack((palette,alpha));indices=np.asarray(im);assert np.array_equal(lut[indices],result)
    cv=cv2.imread(path,cv2.IMREAD_UNCHANGED);assert cv.shape==result.shape and np.array_equal(cv[:,:,[2,1,0,3]],result)
    return result

def mask(a,b):return np.any(a!=b,axis=2)
def count(mask):return int(mask.sum())
def components(m):
 labels,n=ndimage.label(m,structure=np.ones((3,3),np.uint8));counts=np.bincount(labels.ravel());h,w=m.shape;r=[]
 for i,s in enumerate(ndimage.find_objects(labels),1):
  yy,xx=s;r.append({'box_pixels':[xx.start,yy.start,xx.stop,yy.stop],'pixels':int(counts[i]),'bbox':[xx.start/w,yy.start/h,xx.stop/w,yy.stop/h]})
 r.sort(key=lambda v:(v['box_pixels'][1],v['box_pixels'][0],v['box_pixels'][3],v['box_pixels'][2],v['pixels']));return n,r

def compose(id,canvas,name):
    arr=read(id);c=np.array(canvas,np.uint32);a=arr[...,3:4].astype(np.uint32)
    expected=((arr[...,:3].astype(np.uint32)*a+c*(255-a)+127)//255).astype(np.uint8)
    # The ordinary validated 8-bit asset is explicitly composited to a new opaque source.
    im=Image.alpha_composite(Image.new('RGBA',(arr.shape[1],arr.shape[0]),(*canvas,255)),Image.fromarray(arr)).convert('RGB');assert np.array_equal(np.asarray(im),expected)
    p=id+'-'+name+'.png';im.save(p);return p,expected

def cli(a,b):return json.loads(subprocess.run([sys.executable,'-m','blindsight',a,'--compare-pixels-to',b,'-f','json'],capture_output=True,text=True,check=True,timeout=60).stdout)
def mcp(a,b):
 req=[{'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':'2025-06-18','capabilities':{},'clientInfo':{'name':'alpha-asset-replay','version':'1'}}},{'jsonrpc':'2.0','method':'notifications/initialized'},{'jsonrpc':'2.0','id':2,'method':'tools/call','params':{'name':'compare_pixel_changes','arguments':{'first':a,'second':b,'format':'json'}}}]
 r=subprocess.run([sys.executable,'-m','blindsight.mcp_server'],input=''.join(json.dumps(x)+'\n' for x in req),capture_output=True,text=True,check=True,timeout=60,env={**os.environ,'BLINDSIGHT_MCP_JSON_ONLY':'1'});d=json.loads(r.stdout.splitlines()[-1])['result'];assert not d['isError'] and d['structuredContent']==json.loads(d['content'][0]['text']);return d['structuredContent']

def main():
 assets={id:read(id) for id in files};exported={};views=[]
 for id,arr in assets.items():
  for name,canvas in freeze['canvases'].items():exported[id,name]=compose(id,canvas,name)
  d=extract(files[id]['path'],modules=['stats']).to_json();v=d['image_view'];assert v['alpha_zero_pixels']==count(arr[...,3]==0) and v['alpha_partial_pixels']==count((arr[...,3]>0)&(arr[...,3]<255))
  # Existing native color query measures each original over its declared white canvas.
  qs=[{'color':'#000000'},{'color':'#ffffff'}];orig=measure_color_regions_batch(files[id]['path'],qs);manual=measure_color_regions_batch(exported[id,'white'][0],qs);assert orig==manual
  exported_desc=extract(exported[id,'white'][0],modules=['stats']).to_json();assert 'image_view' not in exported_desc
  views.append(dict(id=id,decoded_alpha=v,independent_decoders_equal=True,white_color_query_equal=True,opaque_export_loses_alpha_notice=True))
 rows=[];transport=[]
 for first,second in freeze['pairs']:
  a,b=assets[first],assets[second];native=compare_pixel_changes(files[first]['path'],files[second]['path']);entry=dict(first=first,second=second,original_opaque_contract=native,visible={})
  if a.shape!=b.shape:
   assert native['reason']=='different_dimensions';rows.append(entry);continue
  assert native['reason']=='nonopaque_image' and native['changed_pixels'] is None
  raw=mask(a,b);n,boxes=components(raw);entry['decoded_rgba']={'changed_pixels':count(raw),'alpha_changed_pixels':count(a[...,3]!=b[...,3]),'rgb_changed_pixels':count(mask(a[...,:3],b[...,:3])),'changed_but_both_alpha_zero':count(raw&(a[...,3]==0)&(b[...,3]==0)),'component_count':n,'boxes_sha256':digest(boxes)}
  for name in freeze['canvases']:
   pa,x=exported[first,name];pb,y=exported[second,name];m=mask(x,y);n,boxes=components(m);out=compare_pixel_changes(pa,pb)
   assert out['changed_pixels']==count(m) and out['components']==n and out['changed_fraction']==float(m.mean()) and out['regions']==(boxes if n<=128 else [])
   entry['visible'][name]={'changed_pixels':out['changed_pixels'],'component_count':n,'result_sha256':digest(out),'independent_exact_masks_and_boxes':True,'first_export_sha256':sha(pa),'second_export_sha256':sha(pb)}
   if (first,second) in (('heart','heart-fill'),('heart','heart-hidden'),('rocket-color','rocket-black'),('rocket-color','rocket-color-alpha')) and name in ('white','black'):
    assert cli(pa,pb)==mcp(pa,pb)==out;transport.append(dict(pair=[first,second],canvas=name,sha256=digest(out),all_exact=True))
  rows.append(entry);print(first,second,entry['decoded_rgba'],{k:v['changed_pixels'] for k,v in entry['visible'].items()},flush=True)
 for first,second in [('heart','heart'),('rocket-color','rocket-black'),('heart','rocket-color')]:
  a,b=files[first]['path'],files[second]['path'];r=compare_pixel_changes(a,b);assert cli(a,b)==mcp(a,b)==r;transport.append(dict(pair=[first,second],canvas=None,sha256=digest(r),all_exact=True))
 # Original-source controls from previous frozen fixture; no manual export or cap bypass.
 controls=[];root=Path('../color-batch-research');base=files['heart']['path']
 for name,reason in [('gray16.png','unsupported_sample_depth'),('bytes-cap.png','source_bytes_cap'),('side-cap.png','input_cap'),('area-cap.png','input_cap'),('unsupported.tiff','unsupported_format'),('animated.gif','animated_image')]:
  p=str(root/name);r=compare_pixel_changes(base,p,crop=[0,0,.5,.5]);assert r['reason']==reason and r['changed_pixels'] is None;controls.append(dict(source=name,reason=reason,sha256=sha(p),result=r))
 icc=str(root/'icc.png');r=compare_pixel_changes(icc,icc);assert r['changed_pixels']==0;controls.append(dict(source='icc.png',decoded_only_no_profile_conversion=True,sha256=sha(icc),result=r))
 Path('proof.json').write_text(json.dumps({'assets':views,'pairs':rows,'source_controls':controls,'transport':transport},indent=2)+'\n');print(len(transport),'actual Python CLI strict MCP controls',flush=True)
if __name__=='__main__':main()
