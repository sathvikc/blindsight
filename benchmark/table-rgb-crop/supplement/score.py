"""Apply the frozen rectangular grid and resource gate with no per-case tuning."""
from pathlib import Path
import json,statistics,collections,hashlib,gzip
P=Path(__file__).resolve().parent
def read(n):
 p=P/n
 if p.exists():return json.loads(p.read_text())
 return json.loads(gzip.decompress((P/(n+'.gz')).read_bytes()))
F=read('frozen-cases.json');receipts=read('installed-results.json');out=[];by=collections.defaultdict(dict)
for r in receipts:by[r['id'],r['repeat']][r['mode']]=r
for k,d in by.items():
 a,b=d['old'],d['new'];assert (a['json'],a['text'],a['tables'])==(b['json'],b['text'],b['tables']),k
 assert [{k:v for k,v in x.items() if k!='before'} for x in a['reader']]==[{k:v for k,v in x.items() if k!='before'} for x in b['reader']],k
 assert [{k:v for k,v in x.items() if k not in ('before','after','ms')} for x in a['calls']]==[{k:v for k,v in x.items() if k not in ('before','after','ms')} for x in b['calls']],k

def area(b):return max(0,b[2]-b[0])*max(0,b[3]-b[1])
def iou(a,b):
 i=area([max(a[0],b[0]),max(a[1],b[1]),min(a[2],b[2]),min(a[3],b[3])]);return i/(area(a)+area(b)-i) if area(a)+area(b)-i else 0
for c in F['cases']:
 a,b=[[r for r in receipts if r['id']==c['id'] and r['mode']==m] for m in ['old','new']];assert len(a)==len(b)==3;o=c['oracle'];W,H=c['dimensions'];ref=c['box'];g=a[0]['tables']['tables'];assert all(r['tables']==a[0]['tables'] for r in a+b);matches=[(iou(ref,[u*s for u,s in zip(t['bbox'],[W,H,W,H])]),i,t) for i,t in enumerate(g)];match=max(matches,key=lambda z:(z[0],-z[1])) if matches else None
 before=[statistics.median(r['before']['VmHWM']/1024 for r in x) for x in (a,b)];after=[statistics.median(r['after']['VmHWM']/1024 for r in x) for x in (a,b)];ms=[statistics.median(r['wall_ms'] for r in x) for x in (a,b)];prequal=c['complete'] and not(o['merged'] or o['ragged'] or o['nested']) and o['all_cell_borders'] and c['target_area']<=.4
 candidate=bool(match and match[0]>=.9 and [match[2]['rows'],match[2]['cols']]==[o['rows'],o['cols']] and match[2]['cells'] is not None and all(len(r['reader'])>0 for r in a+b)); qualifies=prequal and candidate and after[0]-after[1]>=20
 rec={'id':c['id'],'family':c['family'],'expected':[o['rows'],o['cols']],'target_area':c['target_area'],'prequalifies':prequal,'observed_grid':None if not match else [match[2]['rows'],match[2]['cols']],'iou':None if not match else match[0],'candidate_index':None if not match else match[1],'total_candidates':len(g),'reader_counts':[len(x['reader']) for x in a+b],'pre_hwm_mib':before,'post_hwm_mib':after,'benefit_mib':after[0]-after[1],'wall_ms':ms,'qualifies':qualifies};out.append(rec);print(c['id'],rec['expected'],rec['observed_grid'],None if not match else round(match[0],3),round(rec['benefit_mib'],2),qualifies)
families=sorted({x['family'] for x in out if x['qualifies']});summary={'primary_gate':'FAIL (unchanged)','supplement_gate':'PASS' if len(families)>=2 else 'FAIL','qualified_families':families,'exact_pairs':len(by),'cases':out};print(summary['supplement_gate'],families);(P/'score.json').write_text(json.dumps(summary,indent=2)+'\n')
