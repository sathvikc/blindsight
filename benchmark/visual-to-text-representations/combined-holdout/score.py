"""Score frozen matched real cases and authored controls, retaining missing/malformed runs."""
import json,sys
from collections import Counter
from pathlib import Path
p=Path(__file__).parent
cases={x['id']:x for x in json.loads((p/'cases.json').read_text())}
assign=json.loads((p/'assignments.json').read_text())
arms=['none','json','indexed','combined'];models=['luna-low','terra-low']
ids=set(cases);real=[id for id,c in cases.items() if not c.get('control')]
def no_duplicates(pairs):
 out={}
 for k,v in pairs:
  if k in out:raise ValueError('duplicate JSON key')
  out[k]=v
 return out
def correct(i,response):
 c=cases[i];a=response['answer']
 return a==c['correct'] or c.get('negative',False) and a=='?'
result={}
for model in models:
 byarm={a:{} for a in arms};errors=[];valid=[]
 for k in range(4):
  f=p/'results'/model/f'packet-{k+1}.txt'
  try:
   raw=json.loads(f.read_text(),object_pairs_hook=no_duplicates)
   if set(raw)!=ids:raise ValueError('missing or extra IDs')
   for x,v in raw.items():
    if set(v)!= {'answer','confidence'} or v['answer'] not in ['A','B','C','D','?'] or v['confidence'] not in ['low','medium','high']:raise ValueError('invalid answer '+x)
  except Exception as e:
   errors.append({'packet':k+1,'error':str(e)});continue
  valid.append(k+1)
  for r in assign:
   if r['packet']==k:byarm[r['arm']][r['id']]=raw[r['id']]
 def subset(a,sel):
  data=byarm[a];expected=len(sel);rows=[(i,data[i]) for i in sel if i in data]
  return {'expected':expected,'available':len(rows),'correct':sum(correct(i,r) for i,r in rows),'attempted':sum(r['answer']!='?' for i,r in rows),'wrong_attempts':sum(r['answer']!='?' and not correct(i,r) for i,r in rows),'abstentions':sum(r['answer']=='?' for i,r in rows),'high_confidence_wrong':sum(r['confidence']=='high' and r['answer']!='?' and not correct(i,r) for i,r in rows),'confidence':{c:{'n':sum(r['confidence']==c for i,r in rows),'correct':sum(r['confidence']==c and correct(i,r) for i,r in rows),'wrong_attempts':sum(r['confidence']==c and r['answer']!='?' and not correct(i,r) for i,r in rows)} for c in ['low','medium','high']}}
 def pair(a,b,sel):
  x,y=byarm[a],byarm[b];both=[i for i in sel if i in x and i in y];wins=[i for i in both if correct(i,x[i]) and not correct(i,y[i])];losses=[i for i in both if not correct(i,x[i]) and correct(i,y[i])]
  return {'n':len(both),'wins':len(wins),'losses':len(losses),'win_ids':wins,'loss_ids':losses}
 strata={s:[i for i in real if cases[i]['stratum']==s] for s in sorted({cases[i]['stratum'] for i in real})}
 result[model]={'valid_packets':valid,'errors':errors,'confirmatory_complete':len(valid)==4,'real':{a:subset(a,real) for a in arms},'categories':{s:{a:subset(a,sel) for a in arms} for s,sel in strata.items()},'controls':{a:subset(a,[i for i in ids if cases[i].get('control')]) for a in arms},'negative_controls':{a:subset(a,[i for i in ids if cases[i].get('negative')]) for a in arms},'pairs':{a+'-vs-'+b:pair(a,b,real) for a,b in [('json','none'),('indexed','none'),('combined','none'),('indexed','json'),('combined','json'),('combined','indexed')]},'pairs_categories':{s:{a+'-vs-'+b:pair(a,b,sel) for a,b in [('combined','json'),('combined','indexed')]} for s,sel in strata.items()}}
print(json.dumps(result,indent=2,sort_keys=True))
