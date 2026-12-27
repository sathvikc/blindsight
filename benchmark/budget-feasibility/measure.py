"""Measure the actual formatter against independent finite-subset enumeration."""
from __future__ import annotations
import hashlib,json,gzip,os,sys,shutil
from pathlib import Path
import PIL,numpy,cv2
from blindsight import extract,__version__
from blindsight.mcp_server import _extract_from_source

HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1]
INPUT=Path(sys.argv[1]).resolve();OUT=Path(sys.argv[2]).resolve()
F=json.loads((HERE/'frozen.json').read_text());R=json.loads((HERE/'requests.json').read_text())
def sha(data):return hashlib.sha256(data).hexdigest()
def verify(row):
 p=(ROOT/row['file']) if row['group']=='authored-control' else (INPUT/row['file'])
 assert sha(p.read_bytes())==row['sha256'],row['id']
 if row['group']=='authored-control':
  target=INPUT/('control-'+row['id']+p.suffix)
  shutil.copyfile(p,target);p=target
 return p.name

def bytes_(s):
 raw=s.encode('utf-8');return {'characters':len(s),'bytes':len(raw),'gzip_bytes':len(gzip.compress(raw,mtime=0)),'sha256':sha(raw)}

def compact(x):return json.dumps(x,ensure_ascii=True,separators=(',',':'))

def project_stats(j):
 # A generic example: preserve the selected module availability and the
 # outer frame/crop metadata; narrow only its actual data fields.
 envelope={k:v for k,v in j.items() if k not in ('source','modules')}
 module=j['modules']['stats']
 chosen={k:module['data'][k] for k in ('brightness','contrast') if k in module['data']} if module['available'] else {}
 return {**envelope,'modules':{'stats':{'available':module['available'],'note':module['note'],'data':chosen}}}

def measure(desc,case,selected_stats):
 full=desc.to_text()
 results=desc.results;n=len(results)
 assert n<=18 and len({r.name for r in results})==n
 sections=[r.to_lines() for r in results]
 footer=full.splitlines()[-1];assert footer=='========================='
 body='\n'.join([line for sec in sections for line in [*sec,'']]+[footer])
 assert full.endswith(body)
 prefix=full[:-len(body)]
 order=sorted(range(n),key=lambda i:{'codes':0,'ocr':1,'tables':2}.get(results[i].name,3))
 def score(mask):
  return sum(1<<(n-j-1) for j,i in enumerate(order) if mask&(1<<i))
 def names(mask):
  return [r.name for i,r in enumerate(results) if mask&(1<<i)]
 def render(mask):
  omitted=[f"{r.name} ({'available' if r.available else 'unavailable'})" for i,r in enumerate(results) if not mask&(1<<i)]
  lines=[]
  if omitted:lines+=['omitted complete sections (budget): '+', '.join(omitted),'Omitted evidence is unknown here; request the module or full output.','']
  for i,s in enumerate(sections):
   if mask&(1<<i):lines += [*s,'']
  return prefix+'\n'.join([*lines,footer])
 masks=[(len(render(mask)),score(mask),mask) for mask in range(1<<n)]
 by_length=sorted(masks);lookup={render(m):m for _,_,m in masks}
 assert render((1<<n)-1)==full
 assert len(lookup)==len(masks),case['id']
 cap=min(len(full),F['exhaustive_cap'])
 practical=sorted(set(F['budgets']+[len(full)]))
 wanted=sorted(set(range(1,cap+1))|set(practical))
 best=None;index=0;summary={'no_feasible':0,'feasible_refused':0,'priority_misses':0,'exact_oracle':0}
 decisions=[];examples=[]
 for budget in wanted:
  while index<len(by_length) and by_length[index][0]<=budget:
   row=by_length[index];index+=1
   if best is None or row[1]>best[1]:best=row
  expected=None if best is None else best[2]
  try:
   t=desc.to_text(max_chars=budget)
   assert len(t)<=budget and t in lookup,(case['id'],budget)
   got=lookup[t]
  except ValueError as e:
   assert str(e)=='max_chars too small for descriptor and omission notice'
   t=None;got=None
  if expected is None:
   assert t is None
   kind='no_feasible'
  elif got is None:kind='feasible_refused'
  elif got!=expected:kind='priority_misses';assert score(got)<score(expected)
  else:kind='exact_oracle'
  if budget<=cap:summary[kind]+=1
  if kind in ('feasible_refused','priority_misses'):
   decisions.append({'budget':budget,'kind':kind,'baseline':None if got is None else names(got),'oracle':names(expected)})
  if budget in practical:
   row={'budget':budget,'kind':kind,'baseline':None if got is None else names(got),'oracle':None if expected is None else names(expected)}
   if t is not None:row['baseline_size']=bytes_(t)
   if expected is not None:row['oracle_size']=bytes_(render(expected))
   examples.append(row)
 j=desc.to_json()
 projection=None
 if 'stats' in j['modules']:
  stats_only=selected_stats.to_json()
  assert stats_only==({k:v for k,v in j.items() if k!='modules'}|{'modules':{'stats':j['modules']['stats']}}),case['id']
  projection={'compact_all_json':bytes_(compact(j)),'pretty_all_json':bytes_(json.dumps(j,indent=2)),
              'compact_stats_module_json':bytes_(compact(stats_only)),'projected_stats_fields':bytes_(compact(project_stats(j)))}
 # Keep actionable tight-budget ranges and exact concrete examples, not giant output dumps.
 ranges={}
 for r in decisions:
  k=r['kind'];a=ranges.setdefault(k,[])
  if a and a[-1][1]+1==r['budget']:a[-1][1]=r['budget']
  else:a.append([r['budget'],r['budget']])
 return {'id':case['id'],'group':case['group'],'options':case['options'],'modules':case.get('modules'),'crop':case.get('crop'),
         'full':bytes_(full),'sections':[{'name':r.name,'available':r.available,'characters':len('\n'.join(s))} for r,s in zip(results,sections)],
         'minimum_feasible':min(x[0] for x in masks),'empty_subset_length':len(render(0)),
         'exhaustive_cap':cap,'summary':summary,'practical':examples,'difference_ranges':ranges,
         'first_difference':decisions[0] if decisions else None,'difference_count_all_tested':len(decisions),
         'projection':projection}
paths={}
for row in F['sources']+F['controls']:paths[row['id']]=verify(row)
os.chdir(INPUT)
cases=[]
for row in F['sources']+F['controls']:
 case=dict(row);case['path']=paths[row['id']];cases.append(case)
for row in R:
 base=next(x for x in F['sources'] if x['id']==row['source'])
 cases.append({**base,**row,'path':paths[base['id']],'group':'supplemental-real'})
out=[]
for case in cases:
 opts=case['options'];mods=case.get('modules')
 if 'crop' in case:desc=_extract_from_source(case['path'],modules=mods,crop=tuple(case['crop']),**opts)
 else:desc=extract(case['path'],modules=mods,**opts)
 if 'crop' in case:stats=_extract_from_source(case['path'],modules=['stats'],crop=tuple(case['crop']),**opts)
 else:stats=extract(case['path'],modules=['stats'],**opts)
 out.append(measure(desc,case,stats));print(case['id'],out[-1]['summary'],out[-1]['difference_ranges'],file=sys.stderr,flush=True)
OUT.write_text(json.dumps({'runtime':__version__,'versions':{'Pillow':PIL.__version__,'numpy':numpy.__version__,'OpenCV':cv2.__version__},'cases':out},indent=2)+'\n')
