"""Actual installed Python/CLI and 3 MCP protocol modes; native 4K source parity."""
from pathlib import Path
import os,sys,json,subprocess,tempfile,hashlib
from PIL import Image
import numpy as np
P=Path(__file__).resolve().parent;ROOT=P.parent;old,new=map(lambda p:Path(p).absolute(),sys.argv[1:3]);F=json.loads((P/'frozen-cases.json').read_text())['cases'];B={r['id']:r for r in json.loads((P/'baseline.json').read_text())};modes=[('2025-06-18',0),('2025-06-18',1),('2024-11-05',0)]
def mcp(exe,n,args,proto,strict):
 req=[{'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':proto,'clientInfo':{'name':'native-roi-review','version':'1'},'capabilities':{}}},{'jsonrpc':'2.0','method':'notifications/initialized'}]
 req.append({'jsonrpc':'2.0','id':2,'method':'tools/list'} if n is None else {'jsonrpc':'2.0','id':2,'method':'tools/call','params':{'name':n,'arguments':args}})
 return [json.loads(x) for x in subprocess.check_output([str(exe.parent/'blindsight-mcp')],input=''.join(json.dumps(x)+'\n' for x in req),text=True,env={**os.environ,'BLINDSIGHT_MCP_JSON_ONLY':str(strict)}).splitlines()][-1]['result']
def unpack(r,proto):
 assert not r['isError'],r;v=json.loads(r['content'][0]['text'])
 if proto=='2025-06-18':assert r['structuredContent']==v
 else:assert 'structuredContent' not in r
 return v
def flags(name,args):
 if name=='measure_color_regions':
  f=['--measure-color',args['color']]
  if 'min_pixels' in args:f+=['--color-min-pixels',str(args['min_pixels'])]
  if 'tolerance' in args:f+=['--color-tolerance',str(args['tolerance'])]
 elif name=='measure_color_palette':f=['--measure-color-palette']+(['--palette-limit',str(args['limit'])] if 'limit' in args else [])
 elif name=='measure_color_regions_batch':return ['--measure-colors',json.dumps(args['queries'])]
 elif name=='measure_color_runs':return ['--measure-color-runs',json.dumps(args)]
 else:return ['--measure-color-connectivity',json.dumps(args)]
 if 'crop' in args:f+=['--crop',*map(str,args['crop'])]
 return f

def five(exe,path,name,args):
 code='import blindsight,json,sys;print(json.dumps(getattr(blindsight,sys.argv[1])(sys.argv[2],**json.loads(sys.argv[3]))))';v=json.loads(subprocess.check_output([str(exe),'-I','-c',code,name,str(path),json.dumps(args)],text=True));assert json.loads(subprocess.check_output([str(exe.parent/'blindsight'),str(path),*flags(name,args),'-f','json'],text=True))==v
 for proto,strict in modes:assert unpack(mcp(exe,name,{'source':str(path),'format':'json',**args},proto,strict),proto)==v
 return v

def digest(v):return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def normalized(box,size):w,h=size;x,y,X,Y=box;return [x/w,y/h,X/w,Y/h]
def prov(v,size,box):return {**v,'coordinate_frame':'crop-local-decoded-image-pixel-edges','region':{'original_width':size[0],'original_height':size[1],'box_pixels':box}}
rows=[]
for c in F:
 path=ROOT/c['source'];assert hashlib.sha256(path.read_bytes()).hexdigest()==c['source_sha'];n=normalized(c['box'],c['size']);color=c['colors'][0];q=[{'color':k,'crop':n} for k in c['colors']]
 for name,key,args in [('measure_color_regions','region',{'color':color,'crop':n}),('measure_color_palette','palette',{'crop':n}),('measure_color_regions_batch','batch',{'queries':q})]:
  a,b=five(old,path,name,args),five(new,path,name,args);assert a==B[c['id']]['current'][key] and b==B[c['id']]['scratch'][key],(c['id'],name)
  rows.append({'id':c['id'],'tool':name,'options':args,'old_sha':digest(a),'new_sha':digest(b),'old':a,'new':b});print(c['id'],name,'exact installed',flush=True)
# Scope and reason parity/new reason, actual source dimensions and derivative provenance.
path=ROOT/F[0]['source'];n=normalized(F[0]['box'],F[0]['size']);controls=[('full-region',path,'measure_color_regions',{'color':'#1b98f8'},'input_cap','input_cap'),('full-palette',path,'measure_color_palette',{},'input_cap','input_cap'),('mixed-batch',path,'measure_color_regions_batch',{'queries':[{'color':'#1b98f8','crop':n},{'color':'#ffffff'}]},'input_cap','input_cap'),('runs-old',path,'measure_color_runs',{'color':'#1b98f8','axis':'rows','positions':[88,96],'span':[39,261]},'input_cap','input_cap'),('connectivity-old',path,'measure_color_connectivity',{'color':'#1b98f8','points':[[39,88],[80,100]]},'input_cap','input_cap'),('region-crop-cap',path,'measure_color_regions',{'color':'#1b98f8','crop':[0,0,1,1]},'input_cap','crop_cap'),('palette-crop-cap',path,'measure_color_palette',{'crop':[0,0,1,1]},'input_cap','crop_cap'),('batch-crop-cap',path,'measure_color_regions_batch',{'queries':[{'color':'#1b98f8','crop':n},{'color':'#ffffff','crop':[0,0,1,1]}]},'input_cap','crop_cap'),('high-depth',P/'controls/gray16.png','measure_color_palette',{'crop':[0,0,.1,.1]},'input_cap','unsupported_sample_depth'),('large-cmyk',P/'controls/jpeg-cmyk.jpg','measure_color_regions',{'color':'#ffffff','crop':[0,0,.1,.1]},'input_cap','unsupported_mode'),('over-source',ROOT/'roi4k-study/rasters/area-over.png','measure_color_palette',{'crop':[0,0,.1,.1]},'input_cap','input_cap')]
for id,path,name,args,old_reason,new_reason in controls:
 a,b=five(old,path,name,args),five(new,path,name,args);assert all(x['reason']==old_reason for x in a.get('results',[a])) and all(x['reason']==new_reason for x in b.get('results',[b]));
 if old_reason==new_reason:assert a==b
 rows.append({'id':id,'tool':name,'options':args,'old_sha':digest(a),'new_sha':digest(b),'old':a,'new':b});print(id,name,'exact scope',flush=True)
# Actual legacy-size native source and actual 4K JPEG/partial alpha source. Explicit export uses same decoded/matte bytes.
for id,path,size,box in [('ordinary',ROOT/'roi4k-study/rasters/pure-ordinary-base.png',[1920,1080],[24,48,126,82]),('jpeg-native',ROOT/'roi4k-study/rasters/pure-retina-base-jpeg95.jpg',[3840,2160],F[0]['box']),('rgba-native',P/'controls/rgba.png',[2048,2049],[2,3,160,101])]:
 n=normalized(box,size)
 with Image.open(path) as im:
  local=im.crop(box)
  if local.mode=='RGBA':item=Image.new('RGB',local.size,'white');item.paste(local,mask=local.getchannel('A'))
  else:item=local.convert('RGB')
  rgb=np.asarray(item);c='#%02x%02x%02x'%tuple(map(int,rgb[0,0]))
 with tempfile.TemporaryDirectory(prefix='color-roi-transport-') as d:
  p=Path(d)/'direct.png';item.save(p)
  for name,args,direct_args in [('measure_color_palette',{'crop':n},{}),('measure_color_regions',{'color':c,'crop':n},{'color':c}),('measure_color_regions_batch',{'queries':[{'color':c,'crop':n},{'color':'#010203','crop':n}]},{'queries':[{'color':c},{'color':'#010203'}]})]:
   a,b=five(old,path,name,args),five(new,path,name,args);raw=five(old,p,name,direct_args);expected={'results':[prov(v,size,box) for v in raw['results']]} if 'results' in raw else prov(raw,size,box);assert b==expected,(id,name)
   if id=='ordinary':assert a==b
   else:assert all(x['reason']=='input_cap' for x in a.get('results',[a]))
   rows.append({'id':id,'tool':name,'options':args,'old_sha':digest(a),'new_sha':digest(b),'old':a,'new':b});print(id,name,'exact direct',flush=True)
check=[];changed={'measure_color_regions','measure_color_regions_batch','measure_color_palette'}
for proto,strict in modes:
 a,b=mcp(old,None,{},proto,strict)['tools'],mcp(new,None,{},proto,strict)['tools'];assert len(a)==len(b)==18;actual=[]
 for x,y in zip(a,b):
  assert x['name']==y['name'];
  if x['name'] in changed:
   assert x['description']!=y['description'];assert {k:v for k,v in x.items() if k!='description'}=={k:v for k,v in y.items() if k!='description'};actual.append(x['name'])
  else:assert x==y
 check.append({'protocol':proto,'strict':strict,'tool_count':18,'only_descriptions_changed':actual})
(P/'installed-transports.json').write_text(json.dumps({'plans':rows,'schema_checks':check},indent=2)+'\n');print('done',len(rows))
