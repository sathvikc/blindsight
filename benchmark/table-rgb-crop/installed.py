"""Actual package-only targets, same interpreter, same dependencies. No scratch substitution."""
import pathlib,json,subprocess,random,os,sys,statistics,gzip
P=pathlib.Path(__file__).resolve().parent; exe=pathlib.Path(sys.argv[1]).absolute();targets=dict(zip(('old','new'),[str(pathlib.Path(x).absolute()) for x in sys.argv[2:4]]));cases=json.loads(gzip.decompress((P/'frozen-cases.json.gz').read_bytes()))['cases'];rng=random.Random(92311); plans=[]
for i in range(3):
 cc=list(cases);rng.shuffle(cc);plans += [(c['id'],[],i) for c in cc]
for c in ('bootstrap-standard','datatables-cell-border','cms-compound-300'):
 plans += [(c,['mixed'],0),(c,['no-text'],0)]
results=[]
for id,opts,i in plans:
 modes=['old','new'];rng.shuffle(modes);pair={}
 for m in modes:
  out=subprocess.check_output([str(exe),'-I',str(P/'installed-worker.py'),id,m,*opts],text=True,env={**os.environ,'BLINDSIGHT_TABLE_TARGET':targets[m]});r=json.loads(out);r['repeat']=i;pair[m]=r;results.append(r);print(id,opts,m,round(r['after']['VmHWM']/1024,2),round(r['wall_ms']),flush=True)
 a,b=pair['old'],pair['new'];assert (a['json'],a['text'],a['tables'])==(b['json'],b['text'],b['tables']),(id,opts)
 assert [{k:v for k,v in x.items() if k!='before'} for x in a['reader']]==[{k:v for k,v in x.items() if k!='before'} for x in b['reader']],(id,opts)
 assert [{k:v for k,v in x.items() if k not in ('before','after','ms')} for x in a['calls']]==[{k:v for k,v in x.items() if k not in ('before','after','ms')} for x in b['calls']],(id,opts)
(P/'installed-results.json').write_text(json.dumps(results,indent=2)+'\n');print('exact',len(plans),'pairs')
