"""Keep every scored result, exact digest, geometry and direct evidence; omit repeated full descriptor bodies."""
from pathlib import Path
import hashlib,json,gzip,statistics
P=Path(__file__).resolve().parent
f={c['id']:c for c in json.loads((P/'freeze.json').read_text())}
all_runs=json.loads((P/'results.json').read_text())
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
def line_count(lines,query):
 q=query.split();return sum(sum(a[i:i+len(q)]==q for i in range(len(a)-len(q)+1)) for a in [s.split() for s in lines])
rows=[];summary=[]
for item in all_runs:
 c=f[item['id']];rr=[]
 for run in item['runs']:
  out={k:v for k,v in run.items() if k not in {'descriptor','text'}}
  out['descriptor_sha256']=digest(run['descriptor']);out['text_sha256']=hashlib.sha256(run['text'].encode()).hexdigest()
  lines=run['descriptor']['modules']['ocr']['data'].get('lines',[])
  out['winning_lines']=lines
  out['winning_word_count']=run['descriptor']['modules']['ocr']['data'].get('word_count')
  out['winning_pass']=run['pass']
  if run['order']=='spatial':
   out['spatial_counts']=[{'query':t['query'],'authored':t['authored_exact_count'],'count':line_count(lines,t['query'])} for t in c['targets']]
  if run['results']:
   for t,r,s in zip(c['targets'],run['results'],out['scores']):
    s['prepared_direct_original_count']=line_count(run['calls'][0]['lines'],t['query'])
    boxes=t['source_pdf_boxes_pixels'];w,h=c['dimensions'];matches=[m for m in r['matches'] if m['status']=='located'];s['source_box_witnesses']=None
    if boxes:
     centers=[((m['bbox'][0]+m['bbox'][2])*w/2,(m['bbox'][1]+m['bbox'][3])*h/2) for m in matches]
     s['source_box_witnesses']={'located_with_witness':len(centers),'center_inside_any_pdf_search_box':sum(any(b[0]<=x<=b[2] and b[1]<=y<=b[3] for b in boxes) for x,y in centers)}
  rr.append(out)
  if run['order']=='engine':
   summary.append({'id':c['id'],'language':run['lang'],'positive_exact_count':sum(s['exact_count'] and s['authored']>0 for s in out['scores']),'positive_targets':sum(s['authored']>0 for s in out['scores']),'positive_presence':sum(s['presence_correct'] and s['authored']>0 for s in out['scores']),'negative_correct':sum(s['presence_correct'] and s['authored']==0 for s in out['scores']),'negative_targets':sum(s['authored']==0 for s in out['scores']),'original_positive_presence':sum(s['prepared_direct_original_count']>0 and s['authored']>0 for s in out['scores']),'actual_located':sum(s['located'] for s in out['scores']),'center_witness_count':sum((s['source_box_witnesses'] or {}).get('located_with_witness',0) for s in out['scores']),'center_inside':sum((s['source_box_witnesses'] or {}).get('center_inside_any_pdf_search_box',0) for s in out['scores']),'wall_ms':run['ms'],'ocr_pass':run['pass'],'engine_calls':len(run['calls'])})
 rows.append({'id':c['id'],'runs':rr})
(P/'compact-results.json').write_text(json.dumps(rows,indent=2,ensure_ascii=False)+'\n')
(P/'summary.json').write_text(json.dumps({'raw_full_results_sha256':hashlib.sha256((P/'results.json').read_bytes()).hexdigest(),'raw_full_results_bytes':(P/'results.json').stat().st_size,'summary':summary},indent=2,ensure_ascii=False)+'\n')
for group in range(4):
 rs=[summary[[r['id'] for r in summary].index(c['id'])+group] for c in list(f.values())[:8]]
 print(group,'all exact',sum(r['positive_exact_count'] for r in rs),'original direct',sum(r['original_positive_presence'] for r in rs),'center witnesses',sum(r['center_inside'] for r in rs),'/',sum(r['center_witness_count'] for r in rs))
