"""Installed Python/CLI and three real MCP stdio modes, old/new output parity."""
from pathlib import Path
import subprocess,sys,json,os,hashlib
P=Path(__file__).resolve().parent;F=json.loads((P/'freeze.json').read_text());sources={x['id']:x for x in F['sources']};old_base,new_base,old_ocr,new_ocr=map(lambda x:Path(x).absolute(),sys.argv[1:5]);modes=[('2025-06-18',0),('2025-06-18',1),('2024-11-05',0)]
def mcp(exe,name,args,proto,strict):
 req=[{'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':proto,'clientInfo':{'name':'rgb-copy-review','version':'1'},'capabilities':{}}},{'jsonrpc':'2.0','method':'notifications/initialized'}]
 req.append({'jsonrpc':'2.0','id':2,'method':'tools/list'} if name is None else {'jsonrpc':'2.0','id':2,'method':'tools/call','params':{'name':name,'arguments':args}})
 rr=[json.loads(x) for x in subprocess.check_output([str(exe.parent/'blindsight-mcp')],input=''.join(json.dumps(x)+'\n' for x in req),text=True,env={**os.environ,'BLINDSIGHT_MCP_JSON_ONLY':str(strict)}).splitlines()];return rr[-1]['result']
def unpack(r,proto):
 assert not r['isError'],r;v=json.loads(r['content'][0]['text'])
 if proto=='2025-06-18':assert r['structuredContent']==v
 else:assert 'structuredContent' not in r
 return v
def five(exe,path,options):
 code='import sys,json,blindsight; print(json.dumps(blindsight.extract(sys.argv[1],**json.loads(sys.argv[2])).to_json()))';v=json.loads(subprocess.check_output([str(exe),'-I','-c',code,str(path),json.dumps(options)],text=True));flags=['-f','json'];args={'source':str(path),'format':'json',**options};name='describe_image'
 if 'modules' in options:flags+=['-m',','.join(options['modules'])]
 if options.get('table_text') is False:flags.append('--no-table-text')
 if 'crop' in options:
  crop=args.pop('crop');args.update(dict(zip(('x0','y0','x1','y1'),crop)));name='inspect_region';flags+=['--crop',*map(str,crop)]
 for k in ('coordinate_frame','color_mode','frame_index','page_index'):
  if k in options:flags+=['--'+k.replace('_','-'),str(options[k])]
 assert json.loads(subprocess.check_output([str(exe.parent/'blindsight'),str(path),*flags],text=True))==v
 for proto,strict in modes:assert unpack(mcp(exe,name,args,proto,strict),proto)==v
 return v
plans=[]
for id in ('arboretum','vondelpark','golden-hours','nist-page'):plans.append((id,{'modules':['stats','structure','shapes']},'base'))
plans += [('golden-hours',{},'base'),('nist-page',{},'base'),('arboretum',{'modules':['stats','tables'],'table_text':False,'crop':[.1,.2,.8,.9]},'base'),('orientation6',{'modules':['stats','colors','tables'],'table_text':False,'coordinate_frame':'display'},'base'),('icc-profile',{'modules':['stats','colors','tables'],'table_text':False,'color_mode':'icc-srgb'},'base'),('gif-later',{'modules':['stats','colors','tables'],'table_text':False,'frame_index':1},'base'),('tiff-page',{'modules':['stats','colors','tables'],'table_text':False,'page_index':1},'base'),('mode-RGB-key',{'modules':['stats','colors']},'base'),('nist-page',{'modules':['ocr']},'ocr'),('nist-page',{'modules':['ocr','tables','stats'],'table_text':False},'ocr')]
receipts=[]
for id,opts,env in plans:
 s=sources[id];path=P/s['path'];assert hashlib.sha256(path.read_bytes()).hexdigest()==s['sha256'];a,b=(old_base,new_base) if env=='base' else (old_ocr,new_ocr);x=five(a,path,opts);y=five(b,path,opts);assert x==y,(id,opts,{k for k in x if x.get(k)!=y.get(k)});x['source']=x['source'].replace(str(path),path.name,1);receipts.append({'id':id,'options':opts,'env':env,'sha256':hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':')).encode()).hexdigest(),'result':x});print(id,opts,env,'exact',flush=True)
schemas=[]
for proto,strict in modes:
 a=mcp(old_base,None,{},proto,strict)['tools'];b=mcp(new_base,None,{},proto,strict)['tools'];assert a==b;schemas.append({'protocol':proto,'strict':strict,'identical_tools':len(a)})
(P/'installed-transports.json').write_text(json.dumps({'plans':receipts,'schemas':schemas},indent=2)+'\n');print('done',len(receipts))
