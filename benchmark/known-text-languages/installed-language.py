"""Actual installed 0.43.0 language results and five transport checks."""
from pathlib import Path
import json,sys,subprocess,os,hashlib,time
import blindsight
from blindsight.modules import ocr
P=Path(__file__).resolve().parent;root=P.parent;exe=Path(sys.executable).parent
assert blindsight.__version__=='0.43.0'
assert Path(os.environ['TESSDATA_PREFIX']).resolve()==(P/'tessdata').resolve()
def mcp(name,args,protocol='2025-06-18',strict=0,env=None,ping=False):
 req=[{'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':protocol,'clientInfo':{'name':'language-review','version':'1'},'capabilities':{}}},{'jsonrpc':'2.0','method':'notifications/initialized'},{'jsonrpc':'2.0','id':2,'method':'tools/call','params':{'name':name,'arguments':args}}]
 if ping:req.append({'jsonrpc':'2.0','id':3,'method':'ping'})
 rows=[json.loads(l) for l in subprocess.check_output([str(exe/'blindsight-mcp')],input=''.join(json.dumps(x)+'\n' for x in req),text=True,env=dict(env or os.environ,BLINDSIGHT_MCP_JSON_ONLY=str(strict))).splitlines()]
 if ping:assert rows[-1]['result']=={};return rows[-2]['result']
 r=rows[-1]['result'];assert not r['isError'],r;v=json.loads(r['content'][0]['text'])
 if protocol=='2025-06-18':assert r['structuredContent']==v
 else:assert 'structuredContent' not in r
 return v
def cli(path,q,language,mode='batch',env=None,opts=None):
 args=[str(exe/'blindsight'),str(path),'-f','json','--text-max-gap-ratio','1']
 args+=['--locate-texts',json.dumps(q,ensure_ascii=False)] if mode=='batch' else ['--locate-text',q[0]]
 if language is not None:args+=['--ocr-language',language]
 if opts and 'crop' in opts:args+=['--crop',*map(str,opts['crop'])]
 return json.loads(subprocess.check_output(args,text=True,env=env))
def expected(c,r):
 q=[]
 for x in r['results']:
  v=dict(x)
  if r['lang'] is not None:v['ocr_language']=r['lang']
  q.append(v)
 return {'results':q}
def norm(v,c,mode='batch'):
 if mode=='single':return {**v,'source':c['relative_path']}
 return {'results':[{**x,'source':c['relative_path']} for x in v['results']]}
f={c['id']:c for c in json.loads((P/'freeze.json').read_text())}
raw={x['id']:x['runs'] for x in json.loads((P/'compact-results.json').read_text())}
out=[]
for id,c in f.items():
 path=root/c['relative_path'];assert hashlib.sha256(path.read_bytes()).hexdigest()==c['raster_sha256']
 q=[t['query'] for t in c['targets']]
 for r in raw[id]:
  if r['order']!='engine':continue
  language=r['lang'];init=[];calls=[];old_run=ocr.subprocess.run;old_read=ocr._extract_words
  def preflight(args,*a,**kw):
   if isinstance(args,list) and '--print-parameters' in args:
    init.append({'args':args,'timeout':kw.get('timeout'),'stdout_discarded':kw.get('stdout')==subprocess.DEVNULL,'shell':kw.get('shell',False)})
   return old_run(args,*a,**kw)
  def read(image,*a,**kw):
   calls.append({'language':kw.get('language'),'dimensions':list(image.size)})
   return old_read(image,*a,**kw)
  ocr.subprocess.run=preflight;ocr._extract_words=read
  t=time.perf_counter()
  try:v=blindsight.locate_text_batch(path,q,max_gap_ratio=1,ocr_language=language)
  finally:ocr.subprocess.run=old_run;ocr._extract_words=old_read
  ms=(time.perf_counter()-t)*1000
  assert norm(v,c)==expected(c,r),(id,language)
  assert len(init)==(0 if language is None else 1)
  assert all(x['language']==language for x in calls) and len(calls)==len(r['calls'])
  if init:assert init[0]['args']==[ocr.pytesseract.pytesseract.tesseract_cmd,'--print-parameters','-l',language] and init[0]['timeout']==5 and init[0]['stdout_discarded'] and not init[0]['shell']
  out.append({'id':id,'language':language,'exact_prototype_result':True,'preflight':init,'reader_calls':calls,'wall_ms':ms,'result':norm(v,c)})
 print(id,'all actual variants exact',flush=True)
 (P/'installed-language-results.json').write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n')
# Predeclared representative one per source, preserving both actual ordered
# combos, explicit singles, misses, English/blank and existing default.
plans=[('census-hin','hin+eng','batch'),('census-tel','eng+tel','batch'),
 ('cms-hin','eng+hin','batch'),('cms-tel','tel+eng','batch'),('cms-ara','ara+eng','batch'),
 ('cdc-spa','spa','batch'),('irs-spa','eng+spa','batch'),('cdc-ara','ara','batch'),
 ('english','eng','batch'),('blank','tel','batch'),('english',None,'batch'),
 ('cms-tel','tel+eng','single'),('census-hin','hin','single'),('cms-ara','ara','single'),
 ('irs-spa','eng+spa','single'),('english','eng','single')]
rows=[]
for id,language,mode in plans:
 c=f[id];path=root/c['relative_path'];q=[t['query'] for t in c['targets']]
 r=next(x for x in raw[id] if x['lang']==language and x['order']=='engine')
 e=expected(c,r)
 if mode=='single':
  e=e['results'][0];q=q[:1];actual=blindsight.locate_text(path,q[0],max_gap_ratio=1,ocr_language=language)
  name='locate_text';args={'source':str(path),'query':q[0],'max_gap_ratio':1,'format':'json'}
 else:
  actual=next(x['result'] for x in out if x['id']==id and x['language']==language)
  actual={'results':[{**x,'source':str(path)} for x in actual['results']]}
  name='locate_text_batch';args={'source':str(path),'queries':q,'max_gap_ratio':1,'format':'json'}
 if language is not None:args['ocr_language']=language
 assert norm(actual,c,mode)==e
 assert norm(cli(path,q,language,mode),c,mode)==e
 for protocol,strict in [('2025-06-18',0),('2025-06-18',1),('2024-11-05',0)]:
  assert norm(mcp(name,args,protocol,strict),c,mode)==e,(id,language,mode,protocol,strict)
 rows.append({'id':id,'language':language,'mode':mode,'all_five_exact':True,'result':e})
 print('transport',id,language,mode,'five exact',flush=True)
 (P/'installed-language-transports.json').write_text(json.dumps(rows,indent=2,ensure_ascii=False)+'\n')
