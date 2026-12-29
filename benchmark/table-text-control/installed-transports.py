"""Verify actual installed old/new API, all 5 transports, reader calls and scope controls."""
from pathlib import Path
import subprocess,json,sys,random,statistics,os,hashlib,base64
import blindsight
P=Path(__file__).resolve().parent;E=Path(sys.executable).parent
old_base,old_ocr,new_base,new_ocr=map(lambda x:Path(x).absolute(),sys.argv[1:5]);assert E==new_ocr.parent
assert blindsight.__version__=='0.46.0'
sources=[]
for loc in (P,P/'supplement'):
 f=json.loads((loc/'freeze.json').read_text());sources += [(x,loc/'rasters'/x['raster']) for x in f['sources']]
def run(exe,s,path,kwargs,version,missing_reader=False):
 plan={'id':s['id'],'path':str(path),'sha256':s['sha256'],'kwargs':kwargs,'version':version}
 return json.loads(subprocess.check_output([str(exe),'-I',str(P/'installed-worker.py'),json.dumps(plan)],text=True,env={**os.environ,**({'PATH':'/nonexistent-blindsight-test-path'} if missing_reader else {})}))
def projection(row):
 v=row['json'];m=v['modules']['tables'];assert m['available'];return {**m['data'],'tables':[{k:x for k,x in y.items() if k!='cells'} for y in m['data']['tables']]}
def config(mode,modules=None):
 d={} if modules is None else {'modules':modules}
 if mode=='skip':d['table_text']=False
 if mode=='explicit':d['table_text']=True
 return d
modes=[('2025-06-18',0),('2025-06-18',1),('2024-11-05',0)]
def mcp(exe,name,args,proto,strict,ping=False):
 req=[{'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':proto,'clientInfo':{'name':'table-text-review','version':'1'},'capabilities':{}}},{'jsonrpc':'2.0','method':'notifications/initialized'}]
 req.append({'jsonrpc':'2.0','id':2,'method':'tools/list'} if name is None else {'jsonrpc':'2.0','id':2,'method':'tools/call','params':{'name':name,'arguments':args}})
 if ping:req.append({'jsonrpc':'2.0','id':3,'method':'ping'})
 out=[json.loads(x) for x in subprocess.check_output([str(exe.parent/'blindsight-mcp')],input=''.join(json.dumps(x)+'\n' for x in req),text=True,env=dict(os.environ,BLINDSIGHT_MCP_JSON_ONLY=str(strict))).splitlines()]
 if ping:assert out[-1]['result']=={};return out[-2]['result']
 return out[-1]['result']
def unpack(r,proto):
 assert not r['isError'],r;v=json.loads(r['content'][0]['text'])
 if proto=='2025-06-18':assert r['structuredContent']==v
 else:assert 'structuredContent' not in r
 return v
transport=[]
for id in ('nlm-1','nasa-planets','mdn-spending','mdn-borderless','noaa-normals','bls-body','irs-8949-entries'):
 s,p=next((s,p) for s,p in sources if s['id']==id)
 for env,exe in [('base',new_base),('ocr',new_ocr)]:
  # Use a real full-crop API parity on positive/negative cases, same source provenance.
  for crop in (None,[0,0,1,1]) if id in ('nlm-1','mdn-borderless') else (None,):
   kwargs={'modules':['tables'],'table_text':False};flags=['-m','tables','--no-table-text','-f','json'];args={'source':str(p),**kwargs,'format':'json'};name='describe_image'
   if crop is not None:kwargs['crop']=crop;flags+=['--crop',*map(str,crop)];args.update(dict(zip(('x0','y0','x1','y1'),crop)));name='inspect_region'
   r=run(exe,s,p,kwargs,'0.46.0');expected={**r['json'],'source':r['json']['source'].replace(p.name,str(p),1)}
   assert json.loads(subprocess.check_output([str(exe.parent/'blindsight'),str(p),*flags],text=True))==expected
   for proto,strict in modes:assert unpack(mcp(exe,name,args,proto,strict),proto)==expected
   transport.append({'id':id,'env':env,'crop':crop,'result':r['json']})
# Schema changes are only added input properties; other tool definitions exact.
schema=[]
for proto,strict in modes:
 old=mcp(old_ocr,None,{},proto,strict)['tools'];new=mcp(new_ocr,None,{},proto,strict)['tools'];assert len(old)==len(new)
 for a,b in zip(old,new):
  if a['name'] in ('describe_image','inspect_region'):
   bb=json.loads(json.dumps(b));prop=bb['inputSchema']['properties'].pop('table_text');assert prop['type']=='boolean' and prop['default'] is True;assert bb==a
  else:assert a==b,(a['name'],b['name'])
 for tool,args in [('describe_image',{'source':'missing','modules':['colors'],'table_text':False}),('inspect_region',{'source':'missing','modules':['tables'],'table_text':'false','x0':0,'y0':0,'x1':1,'y1':1}),('read_text',{'source':'missing','table_text':False}),('locate_text',{'source':'missing','query':'x','table_text':False})]:
  r=mcp(new_ocr,tool,args,proto,strict,ping=True);assert r['isError'] and 'table_text' in r['content'][0]['text']
 schema.append({'protocol':proto,'strict':strict,'two_additive_properties':True,'other_definitions_exact':True,'invalid_scope_ping':True})
# Old vs new omitted and explicit true, representative real table and no-grid across five transports.
old_default=[]
for id in ('nlm-1','mdn-borderless'):
 s,p=next((s,p) for s,p in sources if s['id']==id)
 for env,old,new in [('base',old_base,new_base),('ocr',old_ocr,new_ocr)]:
  args={'source':str(p),'modules':['tables'],'format':'json'};expected=run(old,s,p,{'modules':['tables']},'0.45.0')['json'];expected={**expected,'source':str(p)}
  for exe in (old,new):
   assert json.loads(subprocess.check_output([str(exe.parent/'blindsight'),str(p),'-m','tables','-f','json'],text=True))==expected
   for proto,strict in modes:assert unpack(mcp(exe,'describe_image',args,proto,strict),proto)==expected
  for proto,strict in modes:assert unpack(mcp(new,'describe_image',{**args,'table_text':True},proto,strict),proto)==expected
  old_default.append({'id':id,'env':env,'result':{**expected,'source':p.name}})
# read_text remains ordinary OCR + cells, with no option exposed.
read_text=[]
for id in ('nlm-1','mdn-borderless'):
 s,p=next((s,p) for s,p in sources if s['id']==id)
 for proto,strict in (('2025-06-18',0),('2024-11-05',0)):
  a=mcp(old_ocr,'read_text',{'source':str(p)},proto,strict);b=mcp(new_ocr,'read_text',{'source':str(p)},proto,strict);assert a==b and not a['isError'];read_text.append({'id':id,'protocol':proto,'sha256':hashlib.sha256(a['content'][0]['text'].encode()).hexdigest()})
# Selector controls retain exact old/default geometry and original coordinate metadata.
from PIL import Image
controls=P/'selector-controls';controls.mkdir(exist_ok=True)
s,p=next((s,p) for s,p in sources if s['id']=='nlm-1')
with Image.open(p) as im:table=im.convert('RGB')
blank=Image.new('RGB',table.size,'white');blank.save(controls/'two.gif',save_all=True,append_images=[table],duration=150,loop=0);blank.save(controls/'two.tiff',save_all=True,append_images=[table]);ex=Image.Exif();ex[274]=6;table.save(controls/'rotated.jpg',quality=100,exif=ex)
selectors=[]
for fn,options,flags in [('two.gif',{'frame_index':1},['--frame-index','1']),('two.tiff',{'page_index':1},['--page-index','1']),('rotated.jpg',{'coordinate_frame':'display'},['--coordinate-frame','display'])]:
 p=controls/fn;s={'id':fn,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()};kw={'modules':['tables'],**options};old=run(old_base,s,p,kw,'0.45.0');actual=run(new_base,s,p,{**kw,'table_text':False},'0.46.0');assert {**projection(old),'cell_text_status':'not_requested'}==projection(actual)
 expected={**actual['json'],'source':str(p)};old_json=old['json'];new_json=actual['json'];assert {k:v for k,v in old_json.items() if k!='modules'}=={k:v for k,v in new_json.items() if k!='modules'}
 assert json.loads(subprocess.check_output([str(new_base.parent/'blindsight'),str(p),'-m','tables','--no-table-text','-f','json',*flags],text=True))==expected
 for proto,strict in modes:assert unpack(mcp(new_base,'describe_image',{'source':str(p),'format':'json',**kw,'table_text':False},proto,strict),proto)==expected
 selectors.append({'source':fn,'sha256':s['sha256'],'options':options,'result':actual['json']})
# Inline and URL proof use one exact permitted public raster, transmitted locally.
s,p=next((s,p) for s,p in sources if s['id']=='nlm-1');encoded=base64.b64encode(p.read_bytes()).decode();args={'source':'data:image/png;base64,'+encoded,'modules':['tables'],'table_text':False,'format':'json'}
for proto,strict in modes:
 v=unpack(mcp(new_ocr,'describe_image',args,proto,strict),proto);assert v['source']=='<data URI>' and v['modules']['tables']['data']['cell_text_status']=='not_requested';transport.append({'id':'nlm-1-inline','protocol':proto,'strict':strict,'result':v})
# A loopback local HTTP fixture; opt-in fetch only, no external endpoints or credentials.
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from threading import Thread
calls=[];blob=p.read_bytes()
class Handler(BaseHTTPRequestHandler):
 def do_GET(self):
  calls.append(self.path);self.send_response(200);self.send_header('Content-Length',str(len(blob)));self.end_headers();self.wfile.write(blob)
 def log_message(self,*a):pass
server=ThreadingHTTPServer(('127.0.0.1',0),Handler);thread=Thread(target=server.serve_forever,daemon=True);thread.start()
try:
 url=f'http://127.0.0.1:{server.server_port}/grid.png';args={'source':url,'modules':['tables'],'table_text':False,'format':'json'}
 for proto,strict in modes:
  r=unpack(mcp(new_ocr,'describe_image',args,proto,strict),proto);assert r['modules']['tables']['data']['cell_text_status']=='not_requested';transport.append({'id':'nlm-1-url','protocol':proto,'strict':strict,'result':{**r,'source':'<loopback>'}})
 before=len(calls)
 for proto,strict in modes:assert mcp(new_ocr,'describe_image',{**args,'modules':['colors']},proto,strict,ping=True)['isError']
 assert len(calls)==before==3
finally:server.shutdown();server.server_close()
(P/'installed-transports.json').write_text(json.dumps({'plans':transport,'schema':schema,'old_default':old_default,'selectors':selectors,'url_calls':calls,'read_text':read_text},indent=2)+'\n')
print('done',len(transport),len(old_default),len(selectors),len(read_text))
