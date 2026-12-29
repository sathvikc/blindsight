"""Real installed previous standalone and candidate batch selector/URL/inline parity."""
from pathlib import Path
import json,subprocess,os,threading,http.server,base64,sys,hashlib
from blindsight import locate_text_batch,__version__
P=Path(__file__).resolve().parent;root=P.parent;exe=Path(sys.executable).parent;old=Path(sys.argv[1]).absolute()
assert __version__=='0.42.0'
def old_worker(path,q,opts):
 code='import json,sys;from blindsight import locate_text; p,q,o=sys.argv[1:];print(json.dumps([locate_text(p,x,**json.loads(o)) for x in json.loads(q)]))'
 return json.loads(subprocess.check_output([str(old),'-I','-c',code,str(path),json.dumps(q),json.dumps(opts)],text=True))
def mcp(args,protocol='2025-06-18',strict=0,extra=False):
 req=[{'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':protocol,'clientInfo':{'name':'batch-review','version':'1'},'capabilities':{}}},{'jsonrpc':'2.0','method':'notifications/initialized'},{'jsonrpc':'2.0','id':2,'method':'tools/call','params':{'name':'locate_text_batch','arguments':args}}]
 if extra:req.append({'jsonrpc':'2.0','id':3,'method':'ping'})
 env=dict(os.environ,BLINDSIGHT_MCP_JSON_ONLY=str(strict),NO_PROXY='127.0.0.1,localhost',no_proxy='127.0.0.1,localhost')
 rows=[json.loads(x) for x in subprocess.check_output([str(exe/'blindsight-mcp')],input=''.join(json.dumps(x)+'\n' for x in req),text=True,env=env).splitlines()]
 if extra:assert rows[-1]['result']=={};return rows[-2]['result']
 r=rows[-1]['result'];assert not r['isError'],r;y=json.loads(r['content'][0]['text'])
 if protocol=='2025-06-18':assert r['structuredContent']==y
 else:assert 'structuredContent' not in r
 return y
def normalize(res,path):
 return {'results':[{**r,'source':r['source'].replace(str(root)+'/', '',1)} for r in res['results']]}
plans=[
 ('display','blindsight/examples/display-coordinates/order-encoded.jpg',['ORDER 7391','Total 82.15','missing'],{'coordinate_frame':'display','crop':[0,0,1,1]}),
 ('later-frame','blindsight/examples/animation-frames/status.gif',['READY','missing'],{'frame_index':2,'crop':[0,0,1,1]}),
 ('page','gray-context-study/two-pages.tif',['page','missing'],{'page_index':1,'crop':[0,0,1,1]}),
 ('icc','blindsight/examples/icc-color/swapped.png',['red','green'],{'color_mode':'icc-srgb','crop':[0,0,1,1]}),
 ('transparent','adoption-study/rasters/ui-alpha-before.png',['Open File','Cancel','missing'],{'crop':[0,0,1,1]}),
]
rows=[]
for id,relative,q,options in plans:
 p=root/relative;assert p.exists()
 opts={'match_limit':8,'max_gap_ratio':1,**options}
 old_result={'results':old_worker(p,q,opts)}
 actual=locate_text_batch(p,q,**opts);assert actual==old_result
 argv=[str(exe/'blindsight'),str(p),'--locate-texts',json.dumps(q),'-f','json','--text-max-gap-ratio','1']
 if 'crop' in opts:argv+=['--crop',*map(str,opts['crop'])]
 for k in ('frame_index','page_index','coordinate_frame','color_mode'):
  if k in opts:argv+=['--'+k.replace('_','-'),str(opts[k])]
 assert json.loads(subprocess.check_output(argv,text=True))==actual
 for protocol,strict in [('2025-06-18',0),('2025-06-18',1),('2024-11-05',0)]:
  assert mcp({'source':str(p),'queries':q,'format':'json',**opts},protocol,strict)==actual
 rows.append({'id':id,'input_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'exact':True,'result':normalize(actual,p)})
 print(id,'all five exact',flush=True)
# Actual local loopback URL resolved once; invalid batch must not touch server.
p=root/'adoption-study/rasters/ui-before.png';q=['Cancel','Downloads','missing'];b=p.read_bytes();request_count=[]
class Handler(http.server.BaseHTTPRequestHandler):
 def do_GET(self):
  request_count.append(self.path)
  self.send_response(200);self.send_header('Content-Type','image/png');self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
 def log_message(self,*args):pass
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),Handler);t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
url=f'http://127.0.0.1:{server.server_port}/image'
expected=locate_text_batch(p,q)
try:
 for protocol,strict in [('2025-06-18',0),('2025-06-18',1),('2024-11-05',0)]:
  before=len(request_count)
  actual=mcp({'source':url,'queries':q,'format':'json'},protocol,strict)
  assert actual=={'results':[{**x,'source':url} for x in expected['results']]}
  assert len(request_count)==before+1
  error=mcp({'source':url,'queries':['valid',' '],'format':'json'},protocol,strict,extra=True)
  assert error['isError'] and len(request_count)==before+1
finally:server.shutdown();server.server_close();t.join()
for s,label in [('data:image/png;base64,'+base64.b64encode(b).decode(),'<data URI>'),(base64.b64encode(b).decode(),'<base64 image>')]:
 actual=mcp({'source':s,'queries':q,'format':'json'})
 assert actual=={'results':[{**x,'source':label} for x in expected['results']]},actual['results'][0]['source']
(P/'candidate-selector-results.json').write_text(json.dumps({'selectors':rows,'loopback_one_fetch_each_3_protocols':len(request_count)==3,'invalid_preio_and_ping':True,'inline_data_and_bare_exact':True},indent=2,ensure_ascii=False)+'\n')
print('loopback + inline exact',flush=True)
