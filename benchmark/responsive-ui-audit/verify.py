import json,os,subprocess,sys,hashlib
from pathlib import Path
from measure import cases

def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def cli(*args):return json.loads(subprocess.run([sys.executable,'-m','blindsight',*map(str,args),'-f','json'],capture_output=True,text=True,check=True,timeout=90).stdout)
def mcp(name,**args):
 req=[{'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':'2025-06-18','capabilities':{},'clientInfo':{'name':'responsive-ui-replay','version':'1'}}},{'jsonrpc':'2.0','method':'notifications/initialized'},{'jsonrpc':'2.0','id':2,'method':'tools/call','params':{'name':name,'arguments':{**args,'format':'json'}}}]
 env={**os.environ,'BLINDSIGHT_MCP_JSON_ONLY':'1'};r=subprocess.run([sys.executable,'-m','blindsight.mcp_server'],input=''.join(json.dumps(x)+'\n' for x in req),capture_output=True,text=True,check=True,timeout=90,env=env)
 data=json.loads(r.stdout.splitlines()[-1])['result'];assert not data['isError'],data;assert data['structuredContent']==json.loads(data['content'][0]['text']);return data['structuredContent']
rows=json.load(open('results.json'));colors=json.load(open('exact-color-proof.json'));transport=[]
for r in rows['comparisons']:
 id=r['case'];expected=[]
 if id in ('recolor','hide-label','move','narrow','unrelated'):
  expected.append(('compare_images',r['comparison'],[id+'.png','--compare-to','wide.png'],{'query':id+'.png','reference':'wide.png'}))
 if id in ('scroll','narrow'):
  expected.append(('measure_viewport_overlap',r['viewport_overlap'],['wide.png','--overlap-with',id+'.png'],{'first':'wide.png','second':id+'.png'}))
 for name,d,a,k in expected:
  assert cli(*a)==mcp(name,**k)==d,(id,name);transport.append({'case':id,'tool':name,'sha256':digest(d),'all_exact':True})
for r in rows['patches']:
 if r['reference'] in ('narrow','unrelated') and r['target'] in ('Default','aria-disabled'):
  i=next(i for i,t in enumerate(cases['wide']['targets']) if t['text']==r['target']);q=f'patch-{i}.png';ref=r['reference']+'.png';name='find_occurrences';d=r['occurrences']
  assert cli(q,'--find-occurrences-in',ref)==mcp(name,query=q,reference=ref)==d
  transport.append({'case':r['reference']+':'+r['target'],'tool':name,'sha256':digest(d),'all_exact':True})
for id in ('hide-label','move'):
 c=[x for x in colors['color_queries'] if x['case']==id];results={'results':[x['result'] for x in c]};queries=[{'color':x['color'],'crop':[x['source_box'][0]/1000,x['source_box'][1]/800,x['source_box'][2]/1000,x['source_box'][3]/800]} for x in c]
 assert cli(id+'.png','--measure-colors',json.dumps(queries))==mcp('measure_color_regions_batch',source=id+'.png',queries=queries)==results
 transport.append({'case':id,'tool':'measure_color_regions_batch','sha256':digest(results),'all_exact':True})
compact={'comparisons':[],'patches':[]}
for r in rows['comparisons']:
 row={k:v for k,v in r.items() if k not in ('location','comparison','viewport_overlap')}
 for k in ('location','comparison','viewport_overlap'):
  x=r[k];row[k]={**{a:x[a] for a in ('status','reason','region_count','offset','query_to_reference','checked_query_fraction') if a in x},'sha256':digest(x)}
  if k=='comparison' and x.get('regions'):row[k]['regions']=x['regions']
 compact['comparisons'].append(row)
for r in rows['patches']:
 row={k:v for k,v in r.items() if k not in ('location','occurrences')};loc=r['location'];occ=r['occurrences'];row['location']={**{k:loc[k] for k in ('status','reason') if k in loc},'sha256':digest(loc)};row['occurrences']={**{k:occ[k] for k in ('status','reason','matches') if k in occ},'sha256':digest(occ)};compact['patches'].append(row)
Path('proof.json').write_text(json.dumps(compact,indent=2)+'\n');Path('transport.json').write_text(json.dumps(transport,indent=2)+'\n');print(len(transport),'actual installed Python CLI strict MCP exact')
