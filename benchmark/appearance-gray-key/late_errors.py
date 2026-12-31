import json,os,sys,subprocess
from pathlib import Path
root=Path(sys.argv[1]).resolve();d=Path(sys.argv[2]);out=[]
for depth in (2,4):
 for rev in (False,True):
  a,b=root/f'd{depth}-late.png',root/f'd{depth}-opaque.png'
  if rev:a,b=b,a
  for tool,flag,keys in [('find_occurrences','--find-occurrences-in',('query','reference')),('measure_viewport_overlap','--overlap-with',('first','second'))]:
   p=subprocess.run([sys.executable,'-I','-m','blindsight',str(a),flag,str(b),'-f','json'],capture_output=True,text=True,timeout=15)
   assert p.returncode!=0 and 'transparency key' in p.stderr and not p.stdout, (p.returncode,p.stderr,p.stdout)
   row={'depth':depth,'reverse':rev,'tool':tool,'cli':{'exit':p.returncode,'stderr':p.stderr}}
   for name,v,strict in [('modern','2025-06-18',False),('strict','2025-06-18',True),('legacy','2024-11-05',False)]:
    req=[{'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':v,'clientInfo':{'name':'late-key-audit','version':'1'},'capabilities':{}}},{'jsonrpc':'2.0','method':'notifications/initialized'},{'jsonrpc':'2.0','id':2,'method':'tools/call','params':{'name':tool,'arguments':{keys[0]:str(a),keys[1]:str(b),'format':'json'}}},{'jsonrpc':'2.0','id':3,'method':'ping'}]
    r=subprocess.run([sys.executable,'-I','-m','blindsight.mcp_server'],input=''.join(json.dumps(z)+'\n' for z in req),capture_output=True,text=True,timeout=15,check=True,env={**os.environ,'BLINDSIGHT_MCP_JSON_ONLY':'1' if strict else '0'})
    replies=[json.loads(l) for l in r.stdout.splitlines()];actual=replies[1]['result'];assert actual['isError'] and 'transparency key' in actual['content'][0]['text'] and 'structuredContent' not in actual and replies[2].get('result')=={},replies
    row[name]=actual
   out.append(row)
d.write_text(json.dumps(out,indent=2).replace(str(root),'<fixture>')+'\n')
print('8 malformed late-key CLI and 3 protocol errors, all subsequent pings succeeded')
