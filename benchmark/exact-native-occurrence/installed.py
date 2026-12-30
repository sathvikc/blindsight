from pathlib import Path
import json,os,sys,subprocess
import numpy as np,cv2,PIL,blindsight
from blindsight import find_occurrences
from blindsight.image_occurrences import render_occurrences
from blindsight import mcp_server
from blindsight.mcp_schemas import OUTPUT_SCHEMAS
import jsonschema
cases=json.loads(Path('corpus-freeze.json').read_text())['cases']+json.loads(Path('derived-freeze.json').read_text())+json.loads(Path('stress-freeze.json').read_text())+json.loads(Path('supplemental-freeze.json').read_text())
primary=cases[:48]
def call(c,mode=None):
 try:return find_occurrences(c['query'],c['reference'],**({'match_mode':mode}if mode else {}))
 except Exception as e:return {'exception':type(e).__name__,'message':str(e).replace(str(Path.cwd()),'[study]')}
def run_mcp(cases,version,strict=False,mode='exact'):
 env=dict(os.environ);env['BLINDSIGHT_MCP_JSON_ONLY']='1' if strict else '0'
 requests=[{"jsonrpc":"2.0","id":0,"method":"initialize","params":{"protocolVersion":version,"capabilities":{},"clientInfo":{"name":"fixture","version":"1"}}},{"jsonrpc":"2.0","id":1,"method":"tools/list"}]
 for i,c in enumerate(cases,2):
  args={'query':c['query'],'reference':c['reference'],'format':'json'}
  if mode:args['match_mode']=mode
  requests.append({"jsonrpc":"2.0","id":i,"method":"tools/call","params":{"name":"find_occurrences","arguments":args}})
 requests.append({"jsonrpc":"2.0","id":9999,"method":"ping"})
 p=subprocess.run([sys.executable,'-m','blindsight.mcp_server'],input=''.join(json.dumps(x)+'\n'for x in requests),text=True,capture_output=True,env=env,check=True)
 replies=[json.loads(line)for line in p.stdout.splitlines()];assert [r['id']for r in replies]==[q['id']for q in requests];assert replies[-1]['result']=={}
 out=[]
 for c,reply in zip(cases,replies[2:-1]):
  v=reply['result'];assert not v['isError'],(c['id'],v)
  payload=json.loads(v['content'][0]['text'])
  if version=='2025-06-18':assert v['structuredContent']==payload
  else:assert 'structuredContent' not in v
  out.append(payload)
 return out,replies[1]['result']['tools']
def cli(c,mode=None,fmt='json'):
 cmd=[sys.executable,'-m','blindsight.cli',c['query'],'--find-occurrences-in',c['reference'],'-f',fmt]
 if mode:cmd+=['--occurrence-match-mode',mode]
 p=subprocess.run(cmd,capture_output=True,text=True,check=True)
 return json.loads(p.stdout)if fmt=='json' else p.stdout.strip()
def meta():
 return {'version':blindsight.__version__,'numpy':np.__version__,'opencv':cv2.__version__,'pillow':PIL.__version__,'python':sys.version.split()[0], 'package_target':Path(blindsight.__file__).parent.parent.name}
def main():
 stack,kind=sys.argv[1:3];file=Path(f'installed-{stack}-{kind}.json')
 if kind=='baseline':
  results=[{'id':c['id'],'appearance':call(c)}for c in primary]
  subset=[c for c in primary if c['id']in {'spectre-2-group-1','uikit-1-group-0','gnometris-cyan','spectre-tiny-check','nonopaque-outside'}]
  modern,tools=run_mcp(subset,'2025-06-18',True,mode=None);legacy,_=run_mcp(subset,'2024-11-05',mode=None)
  witness={c['id']:{'cli':cli(c),'modern':a,'legacy':b}for c,a,b in zip(subset,modern,legacy)}
  file.write_text(json.dumps({'meta':meta(),'rows':results,'tools':tools,'witness':witness},indent=2)+'\n');print(stack,kind,len(results),flush=True);return
 baseline=json.loads(Path(f'installed-{stack}-baseline.json').read_text())
 oracle={q['id']:q for q in json.loads(Path('oracle-freeze.json').read_text())}
 vector={q['id']:q['result']for q in json.loads(Path('vector-runs.json').read_text())}
 primary_old={q['id']:q['appearance']for q in baseline['rows']}
 rows=[]
 for c in cases:
  z=call(c,'exact');jsonschema.validate(z,OUTPUT_SCHEMAS['find_occurrences'])
  expected=vector[c['id']];assert z['status']==expected['status'],(c['id'],z,expected)
  if z['status']=='abstain':assert z['reason']==expected['reason'],(c['id'],z,expected)
  else:
   assert [m['box_pixels']for m in z['matches']]==expected['boxes'],c['id']
   for key in ('count','verified_count_lower_bound','preview_truncated','full_checks','checked_pixels'):
    assert z.get(key)==expected.get(key),(c['id'],key,z.get(key),expected.get(key))
  row={'id':c['id'],'exact':z}
  if c['id']in primary_old:
   a=call(c);b=call(c,'appearance');assert a==b==primary_old[c['id']],(c['id'],stack)
   row['appearance']=a;row['appearance_equal']=True
  rows.append(row)
  print(stack,'python',c['id'],z['status'],z.get('count',z.get('verified_count_lower_bound')),flush=True)
 file.write_text(json.dumps({'meta':meta(),'rows':rows},indent=2)+'\n')
 modern,toolmodern=run_mcp(cases,'2025-06-18')
 strict,toolstrict=run_mcp(cases,'2025-06-18',True)
 legacy,toold=run_mcp(cases,'2024-11-05')
 assert {x['name']:x for x in toolstrict if x['name']!='find_occurrences'}=={x['name']:x for x in baseline['tools']if x['name']!='find_occurrences'}
 previous=baseline['witness']
 for c,row,a,b,d in zip(cases,rows,modern,strict,legacy):
  x=cli(c,'exact');assert x==a==b==d==row['exact'],(c['id'],stack)
  row.update(cli=x,modern=a,strict=b,legacy=d)
  if c['id']in previous:
   oldcli=cli(c);explicit=cli(c,'appearance');assert oldcli==explicit==previous[c['id']]['cli']==row['appearance']
  print(stack,'all5',c['id'],flush=True)
 subset=[c for c in primary if c['id']in previous]
 oldm,_=run_mcp(subset,'2025-06-18',True,mode='appearance');oldl,_=run_mcp(subset,'2024-11-05',mode='appearance')
 for c,a,b in zip(subset,oldm,oldl):assert a==b==previous[c['id']]['modern']==previous[c['id']]['legacy']
 for name in ('gnometris-cyan','anchor-collision-negative','nonopaque-outside'):
  c=next(c for c in cases if c['id']==name);assert cli(c,'exact','text')==render_occurrences(call(c,'exact'))
 file.write_text(json.dumps({'meta':meta(),'rows':rows,'tools':toolstrict,'unrelated_schemas_equal':True,'appearance_transport_witnesses':len(subset)},indent=2)+'\n')
 print(stack,'complete',len(rows),flush=True)
if __name__=='__main__':main()
