from __future__ import annotations
import json,hashlib,collections,math
from pathlib import Path
import cv2
from PIL import Image
import numpy as np
from blindsight import extract
cv2.setNumThreads(1)
freeze=json.load(open('freeze.json'));truth={r['name']:r for r in freeze['nodes']};edges={tuple(e) for e in freeze['edges']}
for c in freeze['variants']:assert hashlib.sha256(Path(c['path']).read_bytes()).hexdigest()==c['sha256']

def iou(a,b):
 x=max(0,min(a[2],b[2])-max(a[0],b[0]));y=max(0,min(a[3],b[3])-max(a[1],b[1]));inter=x*y
 return inter/((a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-inter)

def match(nodes):
 out={}
 for name,t in truth.items():
  ranked=sorted([(iou(n['box'],t['box']),n['id']) for n in nodes],reverse=True)
  if ranked and ranked[0][0]>=.8 and (len(ranked)==1 or ranked[0][0]>ranked[1][0]):out[name]={'id':ranked[0][1],'iou':ranked[0][0]}
 counts=collections.Counter(v['id'] for v in out.values());return {k:v for k,v in out.items() if counts[v['id']]==1}

def shortest(a,b,edge_set):
 queue=[(a,[a])];seen={a}
 for u,path in queue:
  if u==b:return path
  for x,y in sorted(edge_set):
   if x==u and y not in seen:seen.add(y);queue.append((y,path+[y]))
 return None

def contours(path):
 with Image.open(path) as im:gray=np.asarray(im.convert('L'));h,w=gray.shape
 binary=np.uint8(gray<128)*255;cs,_=cv2.findContours(binary,cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE);out=[]
 for c in cs:
  x,y,ww,hh=cv2.boundingRect(c)
  if ww<20 or hh<12 or ww>=w-1 or hh>=h-1:continue
  p=cv2.approxPolyDP(c,.02*cv2.arcLength(c,True),True)
  if len(p)!=4 or abs(cv2.contourArea(c))/(ww*hh)<.85:continue
  out.append({'id':len(out),'box':[x/w,y/h,(x+ww)/w,(y+hh)/h]})
 return {'candidate_count':len(out),'matches':match(out)}

def main():
 results=[]
 for c in freeze['variants']:
  d=extract(c['path'],modules=['diagram','containment','scoped_diagram','ocr'],ocr_word_extents=True,ocr_word_limit=2000)
  data=d.to_json();g=d.get('diagram').data;mapping=match(g['nodes']);byid={v['id']:k for k,v in mapping.items()};pairs=[];heads=[];unmapped=[]
  for i,l in enumerate(g['links']):
   a,b=l['ends'];names=[byid.get(a),byid.get(b)]
   if None in names:unmapped.append(i);continue
   pairs.append(tuple(sorted(names)))
   for head in l['heads']:
    other=b if head==a else a;heads.append((byid[other],byid[head]))
  correct_pairs=set(pairs)&{tuple(sorted(e)) for e in edges};correct_heads=set(heads)&edges
  word=d.diagram_word_evidence();exact_labels=[]
  for group in word['groups']:
   name=byid.get(group['node']);
   if name and ' '.join(group['words'])==truth[name]['label']:exact_labels.append(name)
  questions=[]
  for a,b in freeze['questions']:
   measured=d.diagram_path(mapping[a]['id'],mapping[b]['id']) if a in mapping and b in mapping else None
   words=d.diagram_word_path([truth[a]['label']],[truth[b]['label']])
   source=shortest(a,b,edges);recovered=None
   if measured is not None:
    recovered=[a];u=mapping[a]['id']
    for i in measured:
     l=g['links'][i];v=next(x for x in l['ends'] if x!=u);assert v in l['heads'];recovered.append(byid.get(v));u=v
   questions.append({'from':a,'to':b,'literal_source_route':source,'runtime_path':measured,'recovered_aliases':recovered,'word_path':words})
  local=[]
  for name,t in truth.items():
   q=extract(c['path'],modules=['ocr'],crop=t['box']).to_json();local.append({'name':name,'text':q['modules']['ocr']['data']['text'],'expected':t['label'],'box':q['region']['box_pixels']})
  row={'case':c['id'],'descriptor':data,'matched_nodes':mapping,'unmatched_measured_nodes':[n['id'] for n in g['nodes'] if n['id'] not in byid],
       'correct_unordered_pairs':sorted(correct_pairs),'false_unordered_pairs':sorted(set(pairs)-{tuple(sorted(e)) for e in edges}),'unmapped_links':unmapped,
       'correct_directed_heads':sorted(correct_heads),'false_directed_heads':sorted(set(heads)-edges),'exact_label_groups':sorted(set(exact_labels)),
       'word_evidence':word,'route_questions':questions,'source_assisted_local_ocr':local,'direct_contour_baseline':contours(c['path'])}
  results.append(row);print(c['id'],'nodes',len(mapping),len(g['nodes']),'pairs',len(correct_pairs),'heads',len(correct_heads),'false',row['false_directed_heads'],'labels',exact_labels,'local exact',sum(r['text']==r['expected'] for r in local),'contours',len(row['direct_contour_baseline']['matches']),flush=True);print(questions,flush=True)
 Path('results.json').write_text(json.dumps(results,indent=2)+'\n')
if __name__=='__main__':main()
