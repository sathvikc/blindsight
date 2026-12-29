"""Fresh installed 0.42.0 exact batch and old single result parity."""
from pathlib import Path
import json,subprocess,sys,os,time,hashlib,base64
from blindsight import locate_text,locate_text_batch,__version__,extractor
from blindsight.modules import ocr
P=Path(__file__).resolve().parent;root=P.parent
assert __version__=='0.42.0';assert not str(Path(__import__('blindsight').__file__)).startswith(str(root/'blindsight'))
exe=Path(sys.executable).parent
cases=json.loads((P/'frozen.json').read_text());baseline={r['id']:r for r in json.loads((P/'results.json').read_text())}
def cli(path,queries,opts):
 argv=[str(exe/'blindsight'),str(path),'--locate-texts',json.dumps(queries),'-f','json','--text-match-limit',str(opts['match_limit'])]
 if opts.get('max_gap_ratio') is not None:argv+=['--text-max-gap-ratio',str(opts['max_gap_ratio'])]
 if 'crop' in opts:argv+=['--crop',*map(str,opts['crop'])]
 for k in ('frame_index','page_index','coordinate_frame','color_mode'):
  if k in opts:argv+=['--'+k.replace('_','-'),str(opts[k])]
 return json.loads(subprocess.check_output(argv,text=True))
def mcp(args,protocol='2025-06-18',strict=0):
 req=[{'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':protocol,'clientInfo':{'name':'batch-review','version':'1'},'capabilities':{}}},{'jsonrpc':'2.0','method':'notifications/initialized'},{'jsonrpc':'2.0','id':2,'method':'tools/call','params':{'name':'locate_text_batch','arguments':args}}]
 env=dict(os.environ,BLINDSIGHT_MCP_JSON_ONLY=str(strict))
 out=subprocess.check_output([str(exe/'blindsight-mcp')],input=''.join(json.dumps(x)+'\n' for x in req),text=True,env=env)
 r=json.loads(out.splitlines()[-1])['result'];assert not r['isError'],r;value=json.loads(r['content'][0]['text'])
 if protocol=='2025-06-18':assert r['structuredContent']==value
 else:assert 'structuredContent' not in r
 return value
def norm(r,source):return {'results':[{**x,'source':source} for x in r['results']]}
rows=[]
for c in cases:
 p=root/c['relative_path'];assert hashlib.sha256(p.read_bytes()).hexdigest()==c['sha256']
 opts={k:c[k] for k in ('match_limit','max_gap_ratio')};q=c['queries']
 expected={'results':baseline[c['id']]['results']};assert all(x['source']==c['relative_path'] for x in expected['results'])
 modes=[('python',lambda:locate_text_batch(p,q,**opts)),('cli',lambda:cli(p,q,opts)),('modern',lambda:mcp({'source':str(p),'queries':q,'format':'json',**opts})),('strict',lambda:mcp({'source':str(p),'queries':q,'format':'json',**opts},strict=1)),('legacy',lambda:mcp({'source':str(p),'queries':q,'format':'json',**opts},protocol='2024-11-05'))]
 out=[]
 for name,fn in modes:
  t=time.perf_counter();v=fn();elapsed=time.perf_counter()-t
  assert all(x['source']==str(p) for x in v['results'])
  assert norm(v,c['relative_path'])==expected,(c['id'],name)
  out.append({'mode':name,'ms':elapsed*1000,'bytes':len(json.dumps(v,ensure_ascii=False,separators=(',',':')).encode()),'exact':True})
 # Old standalone shape still exact against one representative query per actual plan.
 q0=q[0];single=locate_text(p,q0,**opts);assert {**single,'source':c['relative_path']}==expected['results'][0]
 rows.append({'id':c['id'],'single_parity':True,'transports':out,'results':expected['results']})
 print(c['id'],[(x['mode'],round(x['ms'])) for x in out],flush=True)
 (P/'candidate-installed-results.json').write_text(json.dumps(rows,indent=2,ensure_ascii=False)+'\n')
# Actual independent output ownership under maximum result slots.
c=cases[-1];p=root/c['relative_path'];q=['Item Item Item Item']*8
r=locate_text_batch(p,q,match_limit=32,max_gap_ratio=1)
compact=len(json.dumps(r,ensure_ascii=False,separators=(',',':')).encode())
assert sum(len(m['words']) for x in r['results'] for m in x['matches'])==1024
assert all(x==r['results'][0] for x in r['results'])
r['results'][0]['matches'][0]['words'][0]['quad'][0][0]=-1
assert r['results'][1]['matches'][0]['words'][0]['quad'][0][0]>=0
try:locate_text_batch('/never-read', [' '.join(['Item']*32),' '.join(['Item']*9)],match_limit=25)
except ValueError as e:assert '1024' in str(e)
else:raise AssertionError('1025 accepted')
(P/'candidate-stress-results.json').write_text(json.dumps({'max_word_slots_accepted':1024,'next_boundary_1025_rejected':True,'mutable_results_independent':True,'observed_count':r['results'][1]['observed_match_count'],'returned_matches':len(r['results'][1]['matches']),'compact_bytes':compact},indent=2)+'\n')

# Actual installed candidate invocation counts on the same representative sources.
counts_out=[]
for c in cases[:1]+[cases[2]]:
 p=root/c['relative_path'];opts={k:c[k] for k in ('match_limit','max_gap_ratio')}
 counts={'load_context':0,'ocr_engine_pass':0};old_load=extractor.load_context;old_ocr=ocr._extract_words
 def load(*a,**k):counts['load_context']+=1;return old_load(*a,**k)
 def read(*a,**k):counts['ocr_engine_pass']+=1;return old_ocr(*a,**k)
 extractor.load_context=load;ocr._extract_words=read
 try:
  r=locate_text_batch(p,c['queries'],**opts);assert norm(r,c['relative_path'])=={'results':baseline[c['id']]['results']}
  assert counts=={'load_context':1,'ocr_engine_pass':1}
  counts_out.append({'id':c['id'],**counts,'exact':True})
 finally:extractor.load_context=old_load;ocr._extract_words=old_ocr
(P/'candidate-count-results.json').write_text(json.dumps(counts_out,indent=2)+'\n')
