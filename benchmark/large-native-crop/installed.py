"""Installed 0.45 API parity, frozen real ROI geometry, all public transports and controls."""
from pathlib import Path
import json,hashlib,sys,subprocess,os
from PIL import Image
import numpy as np
import blindsight
P=Path(__file__).resolve().parent;O=P/'rasters';exe=Path(sys.executable).parent;old=Path(sys.argv[1]).absolute()
assert blindsight.__version__=='0.45.0'
F=json.loads((P/'freeze.json').read_text());S=json.loads((P/'supplemental-freeze.json').read_text());raw=json.loads((P/'results.json').read_text())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for s in F['sources']:
 for r in s['captures']:assert sha(O/r['raster'])==r['sha256']
for freeze in ('supplemental-freeze.json','extra-modes-freeze.json','exact-bound-freeze.json','last-boundaries-freeze.json'):
 data=json.loads((P/freeze).read_text());rows=data['controls'] if isinstance(data,dict) else data
 for x in rows:assert sha(O/x['file'])==x['sha256']
def norm_crop(box,size):w,h=size;x0,y0,x1,y1=box;return [x0/w,y0/h,x1/w,y1/h]
def size(p):
 with Image.open(O/p) as im:return list(im.size)
def expected_matches(v,expect):return all(v[k]==x for k,x in expect.items())
def api(a,b,t,crop=None,**kwargs):return blindsight.compare_pixel_changes(O/a,O/b,crop=crop,channel_tolerance=t,**kwargs)
def cli(a,b,t,crop=None,opts=None):
 args=[str(exe/'blindsight'),str(O/a),'--compare-pixels-to',str(O/b),'-f','json']
 if t is not None:args+=['--pixel-channel-tolerance',str(t)]
 if crop is not None:args+=['--crop',*map(str,crop)]
 if opts and 'sample_mode' in opts:args+=['--pixel-sample-mode',opts['sample_mode']]
 return json.loads(subprocess.check_output(args,text=True))
modes=[('2025-06-18',0),('2025-06-18',1),('2024-11-05',0)]
def mcp(exedir,name,args,proto,strict,ping=False):
 req=[{'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':proto,'clientInfo':{'name':'4k-native-crop-review','version':'1'},'capabilities':{}}},{'jsonrpc':'2.0','method':'notifications/initialized'}]
 if name is None:req.append({'jsonrpc':'2.0','id':2,'method':'tools/list'})
 else:req.append({'jsonrpc':'2.0','id':2,'method':'tools/call','params':{'name':name,'arguments':args}})
 if ping:req.append({'jsonrpc':'2.0','id':3,'method':'ping'})
 out=[json.loads(x) for x in subprocess.check_output([str(exedir/'blindsight-mcp')],input=''.join(json.dumps(x)+'\n' for x in req),text=True,env=dict(os.environ,BLINDSIGHT_MCP_JSON_ONLY=str(strict))).splitlines()]
 if ping:assert out[-1]['result']=={};return out[-2]['result']
 return out[-1]['result']
def unpack(r,proto):
 assert not r['isError'],r;v=json.loads(r['content'][0]['text'])
 if proto=='2025-06-18':assert r['structuredContent']==v
 else:assert 'structuredContent' not in r
 return v
def five(a,b,t,crop=None,opts=None):
 options=dict(opts or {});v=api(a,b,t,crop,**options);assert cli(a,b,t,crop,options)==v
 args={'first':str(O/a),'second':str(O/b),'format':'json',**options}
 if crop is not None:args['crop']=crop
 if t is not None:args['channel_tolerance']=t
 for proto,strict in modes:assert unpack(mcp(exe,'compare_pixel_changes',args,proto,strict),proto)==v
 return v
out=[]
for row in raw:
 if 'oracle' not in row:continue
 p=row['plan'];a,b=p['a'],p['b'];s=size(a);box=p['crop'];crop=norm_crop(box,s);t=p.get('tolerance',0)
 v=api(a,b,t,crop);assert expected_matches(v,row['oracle']) and v['first_size']==v['second_size']==s and v['region']['box_pixels']==box and v['region']['original_width']==s[0]
 if p['kind']=='ordinary':assert v==row['runs'][0]['result']
 else:assert row['runs'][0]['result']['reason']=='input_cap'
 if t==0:
  omitted=api(a,b,None,crop);assert {k:x for k,x in v.items() if k!='channel_tolerance'}==omitted
 else:omitted=None
 out.append({'plan':p,'result':v,'omitted_exact':omitted});print('actual',p['source'],p['kind'],p['edit'],t,flush=True)
(P/'installed-real-results.json').write_text(json.dumps(out,indent=2)+'\n')
# Actual supplemental in-place source capability and all resource controls below.
extra=json.loads((P/'extra-modes-results.json').read_text());seen=set();extras=[]
for row in extra:
 p=row['plan'];k=(p['case'],tuple(p['crop']))
 if k in seen:continue
 seen.add(k);a,b=p['a'],p['b'];crop=norm_crop(p['crop'],size(a));v=api(a,b,0,crop)
 assert expected_matches(v,row['result']) and v['region']['box_pixels']==p['crop']
 extras.append({'plan':p,'result':v})
(P/'installed-extra-results.json').write_text(json.dumps(extras,indent=2)+'\n')
# Actual representative transport cases.
transport=[]
for family in ('pure','skeleton','apg'):
 for kind,edit,t in [('retina','text',None),('retina','line',0),('mixed-jpeg','text',16),('ordinary','text',0)]:
  row=next(x for x in out if x['plan']['source']==family and x['plan']['kind']==kind and x['plan']['edit']==edit and (kind!='mixed-jpeg' or x['plan']['tolerance']==t))
  p=row['plan'];v=five(p['a'],p['b'],t,norm_crop(p['crop'],size(p['a'])));exp=row['omitted_exact'] if t is None else row['result'];assert v==exp
  transport.append({'source':family,'kind':kind,'edit':edit,'tolerance':t,'result':v})
# Exact 9M boundary, full/crop cap, explicit whole-source alpha, unsupported modes and format precedence.
g=O/'installed-large-gray16.png';Image.new('I;16',(2001,2000),257).save(g)
gsmall=O/'installed-small-gray16.png';Image.fromarray(np.array([[1,65535]],np.uint16)).save(gsmall)
gsmall2=O/'installed-small-gray16-edited.png';Image.fromarray(np.array([[2,65535]],np.uint16)).save(gsmall2)
small='pure-ordinary-base.png';large='pure-retina-base.png';large2='pure-retina-text.png';box=norm_crop([39,88,261,172],[3840,2160])
for name,a,b,t,crop,opts,reason,expected_count in [
 ('exact9m','exact9m-a.png','exact9m-b.png',0,norm_crop([0,0,1,1],[4000,2250]),{},None,1),
 ('crop-cap',large,large2,16,[0,0,1,1],{},'crop_cap',None),
 ('full-old',large,large2,None,None,{},'input_cap',None),
 ('outer-alpha','opaque-rgba.png','outer-alpha.png',16,box,{},'nonopaque_image',None),
 ('native-tag','pure-retina-base-jpeg95.jpg','tagged-jpeg.jpg',0,box,{},None,0),
 ('gray-key-outer','extra-gray-key-a.png','extra-gray-key-outer.png',0,norm_crop([10,10,250,150],[4096,2197]),{},'nonopaque_image',None),
 ('LA-outer','extra-gray-alpha-a.png','extra-la-outer.png',0,norm_crop([10,10,250,150],[4096,2197]),{},'nonopaque_image',None),
 ('large-gray16',g.name,g.name,None,[0,0,.1,.1],{'sample_mode':'gray16'},'input_cap',None),
 ('small-gray16',gsmall.name,gsmall2.name,None,None,{'sample_mode':'gray16'},None,1),
 ('PNG16-rgb','extra-rgb16-header.png','extra-rgb16-header.png',0,[0,0,.1,.1],{},'unsupported_sample_depth',None),
 ('large-WebP',large,'extra-webp.webp',None,box,{},'input_cap',None),
 ('large-GIF','extra-gif.gif','extra-gif.gif',0,box,{},'input_cap',None),
 ('large-APNG','extra-apng.png','extra-apng.png',0,box,{},'animated_image',None),
 ('mixed-size-forward',small,large,None,box,{},'input_cap',None),
 ('mixed-size-reverse',large,small,None,box,{},'input_cap',None)]:
 v=five(a,b,t,crop,opts);assert v.get('reason')==reason and v['changed_pixels']==expected_count,(name,v)
 if name=='mixed-size-forward':assert v['reason_source']=='second'
 if name=='mixed-size-reverse' or name=='large-WebP':assert v['reason_source']=='first'
 transport.append({'case':name,'result':v})
# Other measurements remain bounded and exact MCP schema unchanged.
assert blindsight.measure_color_regions(O/large,'#ffffff',crop=box)['reason']=='input_cap'
schema=[]
for proto,strict in modes:
 prev=mcp(old.parent,None,{},proto,strict)['tools'];curr=mcp(exe,None,{},proto,strict)['tools'];assert [x for x in prev if x['name']!='compare_pixel_changes']==[x for x in curr if x['name']!='compare_pixel_changes']
 p=next(x for x in prev if x['name']=='compare_pixel_changes');q=next(x for x in curr if x['name']=='compare_pixel_changes')
 assert {k:v for k,v in p.items() if k!='description'}=={k:v for k,v in q.items() if k!='description'}
 schema.append({'protocol':proto,'strict':strict,'all_schema_identical':True,'other_17_definitions_exact':True})
 for extra in ({'crop':[0,0,1.01,1]},{'crop':[0,0,.00001,.00001]},{'frame_index':0},{'page_index':0}):
  r=mcp(exe,'compare_pixel_changes',{'first':str(O/large),'second':str(O/large2),'format':'json',**extra},proto,strict,ping=True)
  assert r['isError']
(P/'installed-transports.json').write_text(json.dumps({'plans':transport,'schemas':schema,'invalid_options_and_ping':True},indent=2)+'\n')
print('all installed',len(out),len(extras),len(transport))
