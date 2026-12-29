"""Exact selected installed color API, CLI, modern/strict/legacy MCP."""
import sys,json,subprocess,os
from pathlib import Path
P=Path
if len(sys.argv)>1 and sys.argv[1]=='worker':
 import blindsight
 p=sys.argv[2];print(json.dumps(blindsight.extract(p,modules=['colors']).to_json()))
else:
 a,b=[P(s).absolute() for s in sys.argv[1:]];rows=[]
 manifest=json.loads(P('performance-next/manifest.json').read_text())
 def read(env,path):
  base=env.parent
  result=json.loads(subprocess.check_output([str(env),'-I',__file__,'worker',path],text=True))
  cli=json.loads(subprocess.check_output([str(base/'blindsight'),path,'-m','colors','-f','json'],text=True))
  assert cli==result
  for protocol,strict in [('2025-06-18',0),('2025-06-18',1),('2024-11-05',0)]:
   req=[{'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':protocol,'clientInfo':{'name':'color-grid-review','version':'1'},'capabilities':{}}},{'jsonrpc':'2.0','method':'notifications/initialized'},{'jsonrpc':'2.0','id':2,'method':'tools/call','params':{'name':'describe_image','arguments':{'source':path,'modules':['colors'],'format':'json'}}}]
   raw=subprocess.check_output([str(base/'blindsight-mcp')],input=''.join(json.dumps(x)+'\n' for x in req),env=dict(os.environ,BLINDSIGHT_MCP_JSON_ONLY=str(strict)),text=True)
   m=json.loads(raw.splitlines()[-1])['result'];assert not m['isError'] and json.loads(m['content'][0]['text'])==result
   if protocol=='2025-06-18':assert m['structuredContent']==result
   else:assert 'structuredContent' not in m
  return result
 for case in manifest:
  x,y=read(a,case['path']),read(b,case['path']);assert x==y,case['id'];rows.append({'id':case['id'],'equal_five_transports_both_releases':True,'result':y});print(case['id'],flush=True)
 P('gray-context-study/installed-transport-results.json').write_text(json.dumps(rows,indent=2)+'\n')
