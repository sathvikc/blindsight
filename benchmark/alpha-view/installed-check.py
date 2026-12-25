import json,subprocess,sys,time,os,statistics
from pathlib import Path
import cv2
from blindsight import extract,__version__
cv2.setNumThreads(1)
root=Path.cwd()
manifest=json.load(open('manifest.json'))
def call(tool,args):
 req={'jsonrpc':'2.0','id':1,'method':'tools/call','params':{'name':tool,'arguments':args}}
 p=subprocess.run([sys.executable,'-m','blindsight.mcp_server'],input=json.dumps(req)+'\n',text=True,capture_output=True,check=True)
 r=json.loads(p.stdout)['result'];assert not r.get('isError'),r
 return json.loads(r['content'][0]['text'])
timings=[]
for row in manifest:
 p=str(root/row['source']); start=time.monotonic();x=extract(p);dt=time.monotonic()-start
 timings.append([row['id'],round(dt,5)])
 if row['id'] in ('mars','calculator0','blank','control-hidden','control-visible','control-palette','cdc','cdc-doc','census-infographic'):
  api=x.to_json();cli=json.loads(subprocess.check_output([sys.executable,'-m','blindsight',p,'-f','json'],text=True))
  mcp=call('describe_image',{'source':p,'format':'json'})
  assert api==cli==mcp,(row['id'],api.keys(),mcp.keys())
  print('API CLI MCP exact',row['id'],flush=True)
 if __version__=='0.19.0' and row['id'] in ('control-hidden','control-palette','calculator0'):
  mcp=call('inspect_region',{'source':p,'x0':0,'y0':0,'x1':1,'y1':1,'modules':['stats','colors'],'format':'json'})
  a=extract(p,modules=['stats','colors']).to_json()
  assert mcp['modules']==a['modules'],row['id']
  if __version__=='0.19.0':assert mcp.get('image_view')==a.get('image_view')
  print('full crop equals direct modules',row['id'],flush=True)
 print(row['id'],dt,flush=True)
print(json.dumps({'version':__version__,'timings':timings,'median':statistics.median(x[1] for x in timings),'max':max(x[1] for x in timings)}),flush=True)
