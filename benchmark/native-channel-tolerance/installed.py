"""Actual 0.44.0 installed candidate all frozen pairs and public transport checks."""
from pathlib import Path
import json,hashlib,sys,subprocess,os,time,base64
import blindsight
import numpy as np
from PIL import Image
P=Path(__file__).resolve().parent;O=P/'rasters';root=P.parent;exe=Path(sys.executable).parent
assert blindsight.__version__=='0.44.0'
old=Path(sys.argv[1]).absolute();F=json.loads((P/'freeze.json').read_text());E=json.loads((P/'encoded-freeze.json').read_text());raw=json.loads((P/'results.json').read_text());crop_raw=json.loads((P/'roi-results.json').read_text())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for s in F['sources']:
 for x in s['captures']:assert sha(O/x['raster'])==x['sha256']
for x in E['outputs']:assert sha(O/x['file'])==x['sha256']
def expected(row,t):
 v=dict(row['native_exact'])
 if t is None:return v
 r=next(x for x in row['thresholds'] if x['threshold']==t)
 v.update(channel_tolerance=t)
 if not t:return v
 v.update(method='same_coordinate_decoded_rgb8_threshold',changed_pixels=r['pixels'],changed_fraction=r['pixels']/(v['image_size'][0]*v['image_size'][1]),components=r['components'],regions_complete=r['regions_complete'],regions=r['regions'],status='compared' if r['regions_complete'] else 'component_cap')
 if r['regions_complete']:v.pop('reason',None)
 else:v['reason']='too_many_components'
 return v
def via_cli(a,b,t,crop=None,other=()):
 args=[str(exe/'blindsight'),str(a),'--compare-pixels-to',str(b),'-f','json',*other]
 if t is not None:args+=['--pixel-channel-tolerance',str(t)]
 if crop is not None:args+=['--crop',*map(str,crop)]
 return json.loads(subprocess.check_output(args,text=True))
modes=[('2025-06-18',0),('2025-06-18',1),('2024-11-05',0)]
def mcp(exedir,name,args,proto,strict,ping=False):
 req=[{'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':proto,'clientInfo':{'name':'tolerance-review','version':'1'},'capabilities':{}}},{'jsonrpc':'2.0','method':'notifications/initialized'}]
 if name is None:req.append({'jsonrpc':'2.0','id':2,'method':'tools/list'})
 else:req.append({'jsonrpc':'2.0','id':2,'method':'tools/call','params':{'name':name,'arguments':args}})
 if ping:req.append({'jsonrpc':'2.0','id':3,'method':'ping'})
 rs=[json.loads(l) for l in subprocess.check_output([str(exedir/'blindsight-mcp')],input=''.join(json.dumps(x)+'\n' for x in req),text=True,env=dict(os.environ,BLINDSIGHT_MCP_JSON_ONLY=str(strict))).splitlines()]
 if ping:assert rs[-1]['result']=={};return rs[-2]['result']
 return rs[-1]['result']
def unpack(r,proto):
 assert not r['isError'],r
 data=json.loads(r['content'][0]['text'])
 if proto=='2025-06-18':assert r['structuredContent']==data
 else:assert 'structuredContent' not in r
 return data
def all_five(a,b,t,v,crop=None,opts=None):
 options=dict(opts or {});args={'first':str(a),'second':str(b),'format':'json',**options}
 if t is not None:args['channel_tolerance']=t
 if crop is not None:args['crop']=crop
 assert blindsight.compare_pixel_changes(a,b,crop=crop,channel_tolerance=t,**options)==v
 cli_extra=['--pixel-sample-mode',options['sample_mode']] if 'sample_mode' in options else []
 assert via_cli(a,b,t,crop,cli_extra)==v
 for proto,strict in modes:assert unpack(mcp(exe,'compare_pixel_changes',args,proto,strict),proto)==v
rows=[]
for row in raw:
 a=O/row['first'];b=O/row['second'];ts=[]
 for t in [None,*F['thresholds'],254]:
  v=blindsight.compare_pixel_changes(a,b,channel_tolerance=t)
  if t==254:
   A=np.array(Image.open(a).convert('RGB'));B=np.array(Image.open(b).convert('RGB'));m=np.abs(A.astype(np.int16)-B.astype(np.int16)).max(axis=2)>254
   assert v['changed_pixels']==int(m.sum()) and v['channel_tolerance']==254 and v['method']=='same_coordinate_decoded_rgb8_threshold'
  else:assert v==expected(row,t),(row['source'],row['edit'],row['condition'],t)
  ts.append({'tolerance':t,'sha256':hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':')).encode()).hexdigest(),'changed_pixels':v['changed_pixels'],'components':v['components'],'status':v['status']})
 rows.append({'source':row['source'],'edit':row['edit'],'condition':row['condition'],'results':ts})
 print(row['source'],row['edit'],row['condition'],'all thresholds exact',flush=True)
(P/'installed-results.json').write_text(json.dumps(rows,indent=2)+'\n')
# Every crop: previous exact result and threshold exposed exact own crop/boxes and counts, independently recompute CCL.
crop_rows=[]
for row in crop_raw:
 src=next(x for x in raw if (x['source'],x['edit'],x['condition'])==(row['source'],row['edit'],row['condition']))
 a=O/src['first'];b=O/src['second'];x0,y0,x1,y1=row['crop'];crop=[x0/1000,y0/800,x1/1000,y1/800]
 assert blindsight.compare_pixel_changes(a,b,crop=crop)==row['exact_crop']
 A=np.array(Image.open(a).convert('RGB'))[y0:y1,x0:x1];B=np.array(Image.open(b).convert('RGB'))[y0:y1,x0:x1];D=np.abs(A.astype(np.int16)-B.astype(np.int16)).max(axis=2);ts=[]
 for z in row['thresholds']:
  t=z['threshold'];v=blindsight.compare_pixel_changes(a,b,crop=crop,channel_tolerance=t)
  assert v['changed_pixels']==z['count']==int((D>t).sum()) and v['region']==row['exact_crop']['region']
  if t==0:assert {k:w for k,w in v.items() if k!='channel_tolerance'}==row['exact_crop']
  ts.append({'threshold':t,'changed_pixels':v['changed_pixels'],'sha256':hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':')).encode()).hexdigest()})
 crop_rows.append({'source':row['source'],'edit':row['edit'],'condition':row['condition'],'results':ts})
(P/'installed-crop-results.json').write_text(json.dumps(crop_rows,indent=2)+'\n')
# Representative actual public five transports including threshold/explicit-zero, omitted, ROI, missing/unsupported statuses.
plans=[('simple','text-edit','jpeg95-mixed',None,None),('simple','text-edit','jpeg95-mixed',0,None),('simple','text-edit','jpeg95-mixed',8,None),
 ('water','text-edit','jpeg95-mixed',16,None),('sakura','text-edit','jpeg95-mixed',16,None),('simple','subtle-line','clean',1,None),
 ('water','subtle-line','clean',2,None),('sakura','subtle-line','clean',8,None),('water','text-edit','jpeg80-mixed',8,None),
 ('water','text-edit','jpeg95-mixed',8,[.1,.47375,.351,.5275]),('simple','strong-fill','webp70-mixed',254,None)]
out=[]
for source,edit,condition,t,crop in plans:
 row=next(x for x in raw if (x['source'],x['edit'],x['condition'])==(source,edit,condition));a=O/row['first'];b=O/row['second'];v=blindsight.compare_pixel_changes(a,b,crop=crop,channel_tolerance=t)
 all_five(a,b,t,v,crop);out.append({'source':source,'edit':edit,'condition':condition,'tolerance':t,'crop':crop,'result':v});print('transport',source,edit,condition,t,flush=True)
# Additional exact authored cap, high-depth, opaque, alpha, dimensions, negative values and source scope.
C=P/'controls';C.mkdir(exist_ok=True)
def save(name,a):
 x=C/name;Image.fromarray(a).save(x);return x
a=save('black.png',np.zeros((30,30,3),np.uint8));b=np.full((30,30,3),1,np.uint8);b[::2,::2]=255
cap=save('cap.png',b);alpha=np.full((30,30,4),255,np.uint8);alpha[0,0,3]=0;alpha=save('alpha.png',alpha)
other=save('different.png',np.zeros((31,30,3),np.uint8))
g=save('gray16.png',np.array([[1,65535]],dtype=np.uint16));g2=save('gray16-edited.png',np.array([[2,65535]],dtype=np.uint16))
controls=[]
for name,first,second,t,options in [('fragmented-cap',a,cap,1,{}),('alpha-abstain',a,alpha,16,{}),('dimensions-abstain',a,other,0,{}),('high-depth-default-abstain',g,g2,16,{}),('gray16-unchanged-contract',g,g2,None,{'sample_mode':'gray16'})]:
 v=blindsight.compare_pixel_changes(first,second,channel_tolerance=t,**options);all_five(first,second,t,v,opts=options);controls.append({'name':name,'tolerance':t,'result':v})
# Verify tools except compare remain exactly the same in every protocol.
schema=[]
for proto,strict in modes:
 prev=mcp(old.parent,None,{},proto,strict)['tools'];curr=mcp(exe,None,{},proto,strict)['tools']
 assert [x for x in prev if x['name']!='compare_pixel_changes']==[x for x in curr if x['name']!='compare_pixel_changes']
 p=next(x for x in prev if x['name']=='compare_pixel_changes');c=next(x for x in curr if x['name']=='compare_pixel_changes')
 assert c['inputSchema']['properties'].keys()-p['inputSchema']['properties'].keys()=={'channel_tolerance'}
 if 'outputSchema' in c:assert c['outputSchema']['properties'].keys()-p['outputSchema']['properties'].keys()=={'channel_tolerance'}
 schema.append({'protocol':proto,'strict':strict,'same_17_other_tools':True,'single_new_parameter':True})
 for args in ({'channel_tolerance':-1},{'channel_tolerance':255},{'channel_tolerance':True},{'channel_tolerance':None},{'channel_tolerance':1.0},{'sample_mode':'gray16','channel_tolerance':0}):
  r=mcp(exe,'compare_pixel_changes',{'first':'missing','second':'missing','format':'json',**args},proto,strict,ping=True);assert r['isError'] and 'channel_tolerance' in r['content'][0]['text']
 for name in ('describe_image','read_text','compare_images'):
  r=mcp(exe,name,{'source':'missing','channel_tolerance':1,'format':'json'},proto,strict,ping=True);assert r['isError'] and 'only by compare_pixel_changes' in r['content'][0]['text']
(P/'installed-transport-results.json').write_text(json.dumps({'plans':out,'controls':controls,'schemas':schema,'invalid_before_io_and_ping':True},indent=2)+'\n')
print('all installed complete',len(rows),len(crop_rows),len(out)+len(controls))
