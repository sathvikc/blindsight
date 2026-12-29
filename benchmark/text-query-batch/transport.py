"""Actual installed public single-query and full-descriptor transport controls."""
import json,subprocess,os,sys,time,hashlib
from pathlib import Path
from blindsight import extract,locate_text,__version__
from blindsight.text_locations import project_text_locations
from blindsight import extractor
from blindsight.modules import ocr
P=Path(__file__).resolve().parent;root=P.parent;exe=Path(sys.executable).parent;cases={x['id']:x for x in json.loads((P/'frozen.json').read_text())}
def bytes_json(x):return len(json.dumps(x,ensure_ascii=False,separators=(',',':')).encode())
def query(path,q,case):return {'source':str(path),'query':q,'match_limit':case['match_limit'],'max_gap_ratio':case['max_gap_ratio'],'format':'json'}
def descriptor(path):return {'source':str(path),'modules':['ocr'],'ocr_order':'engine','ocr_word_limit':2000,'ocr_word_extents':True,'format':'json'}
def cli(path,case):
 start=time.perf_counter();responses=[]
 for q in case['queries']:
  data=subprocess.check_output([str(exe/'blindsight'),str(path),'--locate-text',q,'--text-match-limit',str(case['match_limit']),'--text-max-gap-ratio',str(case['max_gap_ratio']),'-f','json'],text=True);responses.append(json.loads(data))
 elapsed=time.perf_counter()-start;t=time.perf_counter()
 full=json.loads(subprocess.check_output([str(exe/'blindsight'),str(path),'-m','ocr','--ocr-order','engine','--ocr-word-limit','2000','--ocr-word-extents','-f','json'],text=True))
 return responses,full,elapsed*1000,(time.perf_counter()-t)*1000
def mcp(path,case,protocol,strict):
 env=dict(os.environ,BLINDSIGHT_MCP_JSON_ONLY=str(strict))
 header=[{'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':protocol,'clientInfo':{'name':'batch-study','version':'1'},'capabilities':{}}},{'jsonrpc':'2.0','method':'notifications/initialized'}]
 def run(requests):
  t=time.perf_counter();out=subprocess.check_output([str(exe/'blindsight-mcp')],input=''.join(json.dumps(x)+'\n' for x in header+requests),env=env,text=True)
  rows=[json.loads(x) for x in out.splitlines()][1:];res=[]
  for r in rows:
   m=r['result'];assert not m['isError'];v=json.loads(m['content'][0]['text'])
   if protocol=='2025-06-18':assert m['structuredContent']==v
   res.append(v)
  return res,(time.perf_counter()-t)*1000
 qs=[{'jsonrpc':'2.0','id':i+2,'method':'tools/call','params':{'name':'locate_text','arguments':query(path,q,case)}} for i,q in enumerate(case['queries'])]
 out,a=run(qs);full,b=run([{'jsonrpc':'2.0','id':2,'method':'tools/call','params':{'name':'describe_image','arguments':descriptor(path)}}])
 return out,full[0],a,b
allout=[]
for id in ('gnome','fda','pico'):
 case=cases[id];path=root/case['relative_path'];d=extract(path,modules=['ocr'],ocr_order='engine',ocr_word_limit=2000,ocr_word_extents=True);ref=d.to_json();expect=[project_text_locations(d,tuple(q.split()),case['match_limit'],case['max_gap_ratio']) for q in case['queries']]
 receipts=[]
 for mode,f in [('cli',lambda:cli(path,case)),('mcp-modern',lambda:mcp(path,case,'2025-06-18',0)),('mcp-strict',lambda:mcp(path,case,'2025-06-18',1)),('mcp-legacy',lambda:mcp(path,case,'2024-11-05',0))]:
  rs,full,one,two=f();assert rs==expect and full==ref,(id,mode)
  receipts.append({'mode':mode,'repeated_ms':one,'full_descriptor_ms':two,'repeated_bytes':sum(bytes_json(x) for x in rs),'full_descriptor_bytes':bytes_json(full),'exact':True})
 allout.append({'id':id,'transports':receipts,'results':[{**r,'source':case['relative_path']} for r in expect]})
 print(id,[(x['mode'],round(x['repeated_ms']),round(x['full_descriptor_ms'])) for x in receipts],flush=True)
 (P/'transport-results.json').write_text(json.dumps(allout,indent=2,ensure_ascii=False)+'\n')
