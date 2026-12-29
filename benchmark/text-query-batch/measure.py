import json,time,subprocess,random,hashlib,sys,os,statistics
from pathlib import Path
from blindsight import extract,locate_text
from blindsight.text_locations import project_text_locations
P=Path(__file__).resolve().parent;root=P.parent
raw=(P/'frozen.json').read_bytes();assert hashlib.sha256(raw).hexdigest()=='285ca7a7d7260e7bb6f8b7e55393045ab549faa1a76511e7fc71bfa123fdc5ce'
cases=json.loads(raw)
def bytes_json(o):return len(json.dumps(o,ensure_ascii=False,separators=(',',':')).encode())
def manual(d,queries,limit):
 """Independent caller recipe over public JSON; no product private linker."""
 o=d.get('ocr')
 if not o.available:return None
 data=o.data;ext=data['word_extents'];cent=data['word_boxes']; cursor=0;error=False;lines=[]
 for i,line in enumerate(data['line_boxes']):
  tokens=line['text'].split();here=[None]*len(tokens);pos=0
  while cursor<len(ext) and pos<len(tokens) and not error:
   word=ext[cursor];ts=word['text'].split()
   if not ts or cent[cursor]['text']!=word['text'] or tokens[pos:pos+len(ts)]!=ts:
    error=True;here=[None]*len(tokens);break
   if len(ts)==1:here[pos]=word
   cursor+=1;pos+=len(ts)
  lines.append((i,tokens,here))
 results=[]
 for q in queries:
  want=q.split();found=[]
  for i,tokens,here in lines:
   for pos in range(len(tokens)-len(want)+1):
    if tokens[pos:pos+len(want)]!=want:continue
    ww=here[pos:pos+len(want)]
    if any(w is None or not w['within_image'] or w['bbox'] is None or w['quad'] is None for w in ww):found.append({'line':i,'status':'unlocated'});continue
    boxes=[w['bbox'] for w in ww]
    union=[min(b[0] for b in boxes),min(b[1] for b in boxes),max(b[2] for b in boxes),max(b[3] for b in boxes)]
    found.append({'line':i,'status':'located','bbox':union,'words':[{k:w[k] for k in ('text','confidence','quad','bbox')} for w in ww]})
  results.append({'query':' '.join(want),'count':len(found),'hits':found[:limit]})
 return results
def projection(d,case):
 return [project_text_locations(d,tuple(q.split()),case['match_limit'],case['max_gap_ratio']) for q in case['queries']]
def repeated(path,case):
 return [locate_text(path,q,match_limit=case['match_limit'],max_gap_ratio=case['max_gap_ratio']) for q in case['queries']]
def once(path,case):
 d=extract(path,modules=['ocr'],ocr_word_limit=2000,ocr_word_extents=True,ocr_order='engine');return d,projection(d,case)
def compare_manual(d,case,results):
 direct=manual(d,case['queries'],case['match_limit'])
 if direct is None:return None
 assert len(direct)==len(results)
 for a,b in zip(direct,results):
  assert a['query']==b['query'] and a['count']==b['observed_match_count']
  assert a['hits']==[{k:v for k,v in x.items() if k in ('line','status','bbox','words')} for x in b['matches']]
 return len(direct)
def digest(rs):return hashlib.sha256(json.dumps(rs,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
results=[]
for case in cases:
 path=str(root/case['relative_path']);assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==case['sha256']
 # one warm full call, compare exact per-query on every timed pair
 warm,wr=once(path,case);assert compare_manual(warm,case,wr)==len(case['queries'])
 mode_orders=[['repeated','once'],['once','repeated'],['repeated','once']] if case['kind']=='public_real_source' else [['once','repeated']]
 random.Random(4151+len(results)).shuffle(mode_orders)
 timings=[]
 for i,order in enumerate(mode_orders):
  observed={}
  for m in order:
   t=time.perf_counter()
   if m=='repeated':rr=repeated(path,case);d=None
   else:d,rr=once(path,case)
   elapsed=time.perf_counter()-t
   assert rr==wr,(case['id'],m,i)
   observed[m]={'ms':elapsed*1000,'digest':digest(rr)}
   if d is not None:assert compare_manual(d,case,rr)==len(case['queries'])
  timings.append({'pair':i,'order':order,**observed})
 # sanitize source path only after measuring byte count. Raw recognized unrelated text isn't stored.
 bytes_full=bytes_json(warm.to_json());bytes_repeated=sum(bytes_json(x) for x in wr);bytes_batch=bytes_json({'results':wr})
 projected=[{**r,'source':case['relative_path']} for r in wr]
 o=warm.get('ocr').data
 entry={'id':case['id'],'kind':case['kind'],'word_count':o['word_count'],'word_boxes_count':o['word_boxes_count'],'word_boxes_truncated':o['word_boxes_truncated'],'ocr_pass':o['pass'],'timings':timings,'full_descriptor_bytes':bytes_full,'repeated_result_bytes_sum':bytes_repeated,'hypothetical_batch_result_bytes':bytes_batch,'manual_exact_queries':len(wr),'results':projected}
 results.append(entry);(P/'results.json').write_text(json.dumps(results,indent=2,ensure_ascii=False)+'\n')
 print(case['id'],'words',o['word_count'],'timing repeated vs once',round(statistics.median(x['repeated']['ms'] for x in timings)),round(statistics.median(x['once']['ms'] for x in timings)),'bytes',bytes_full,bytes_batch,'counts',[(r['query'],r['observed_match_count'],sum(x['status']=='unlocated' for x in r['matches'])) for r in wr],flush=True)
