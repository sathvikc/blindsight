import json, time
from pathlib import Path
from blindsight import extract
from blindsight.mcp_server import _tool_read_text
from blindsight.diagram_words import _extent

def union(boxes):return [min(b[0] for b in boxes),min(b[1] for b in boxes),max(b[2] for b in boxes),max(b[3] for b in boxes)]
def bytes_json(x):return len(json.dumps(x,separators=(',',':'),ensure_ascii=False).encode())
def get_matches(ocr, query):
 words=ocr['word_extents'];boxes=ocr['word_boxes'];lines=ocr['line_boxes'];at=0;hits=[];want=query.split();broken=False
 for ln,line in enumerate(lines):
  tokens=line['text'].split(' '); start=at
  for word in tokens:
   if at==len(words):break
   if boxes[at]['text']!=word or words[at]['text']!=word:broken=True;break
   at+=1
  verified=0 if broken else at-start
  for i in range(len(tokens)-len(want)+1):
   if tokens[i:i+len(want)]!=want:continue
   hit={'line':ln,'status':'unlocated'}
   if i+len(want)<=verified and not broken:
    extent=words[start+i:start+i+len(want)]
    if all(_extent(e) is not None and e['within_image'] for e in extent):
     hit={'line':ln,'status':'located','bbox':union([e['bbox'] for e in extent]),'words':extent}
   hits.append(hit)
  if broken: at=len(words)
 return {'query':query,'observed_matches':len(hits),'truncated':ocr['word_boxes_truncated'],'recognition_confidence':ocr['confidence'],'hits':hits[:8],'more_matches':len(hits)>8}

def geometry(p,q,dim):
 ix=max(0,min(p[2],q[2])-max(p[0],q[0]));iy=max(0,min(p[3],q[3])-max(p[1],q[1]));a=(p[2]-p[0])*(p[3]-p[1]);b=(q[2]-q[0])*(q[3]-q[1]);iou=ix*iy/(a+b-ix*iy) if a+b>ix*iy else 0
 c=[(p[i]+p[i+2])/2 for i in range(2)];inside=all(q[i]-2/dim[i]<=c[i]<=q[i+2]+2/dim[i] for i in range(2));return iou,inside and iou>=.4 and p[2]-p[0]<=1.5*(q[2]-q[0])
def score(pred,oracle,dim):
 seen=set();results=[]
 for p in pred:
  eligible=[(geometry(p,q,dim)[0],j) for j,q in enumerate(oracle) if j not in seen and geometry(p,q,dim)[1]]
  if eligible:
   j=max(eligible)[1];seen.add(j);results.append('exact')
  else:results.append('unverified')
 return {'matched':len(seen),'unverified':results.count('unverified'),'missed':len(oracle)-len(seen)}

frozen=json.load(open('frozen.json'));res={}
for n,c in frozen['cases'].items():
 path=str(Path('rasters/'+n+'.png').resolve()); args=dict(modules=['ocr'],ocr_order='engine',ocr_word_extents=True)
 t=time.monotonic(); d=extract(path,ocr_word_limit=2000,**args);elapsed=time.monotonic()-t; o=d.get('ocr').data
 d80=extract(path,ocr_word_limit=80,**args); o80=d80.get('ocr').data
 t=time.monotonic();read=_tool_read_text({'source':path,'ocr_order':'engine','include_positions':True});readtime=time.monotonic()-t
 out={'dimensions':c['dimensions'],'words':o['word_count'],'engine_pass':o['pass'],'ocr_seconds':elapsed,'read_text_seconds':readtime,'describe_compact_bytes':bytes_json(d.to_json()),'describe_pretty_bytes':len(json.dumps(d.to_json(),indent=2).encode()),'read_text_bytes':len(read.encode()),'default_compact_bytes':bytes_json(d80.to_json()),'source_oracle_words':c['word_count'],'queries':{}}
 for q,truth in c['queries'].items():
  found=get_matches(o,q);small=get_matches(o80,q);p=[h['bbox'] for h in found['hits'] if h['status']=='located'];line=[];want=q.split()
  for l in o['line_boxes']:
   ts=l['text'].split(' ')
   for i in range(len(ts)-len(want)+1):
    if ts[i:i+len(want)]==want:line.append([l[k] for k in ('x0','y0','x1','y1')])
  out['queries'][q]={'oracle_count':len(truth),'prototype_bytes':bytes_json(found),'prototype':found,'cap80':{'observed_matches':small['observed_matches'],'located':sum(h['status']=='located' for h in small['hits']),'truncated':small['truncated']},'full_score':score(p,truth,c['dimensions']),'line_score':score(line,truth,c['dimensions'])}
 res[n]=out;Path('results.json').write_text(json.dumps(res,indent=2)+'\n');print(n, 'words',o['word_count'], 'source',c['word_count'], 'describe',out['describe_compact_bytes'],'read',out['read_text_bytes'],[(q,i['oracle_count'],i['full_score'],i['prototype_bytes']) for q,i in out['queries'].items()],flush=True)
