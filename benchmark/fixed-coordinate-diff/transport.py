import hashlib,json,subprocess,sys,os
from pathlib import Path
from blindsight import extract,compare_images
from measure import cases,roi
p=json.load(open('proof.json')); rows={x['case']:x for x in p['cases']}
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def cli(*a):return json.loads(subprocess.run([sys.executable,'-m','blindsight',*map(str,a),'-f','json'],capture_output=True,text=True,check=True,timeout=90).stdout)
def mcp(name,**args):
 req=[{'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':'2025-06-18','capabilities':{},'clientInfo':{'name':'fixed-diff-replay','version':'1'}}},{'jsonrpc':'2.0','method':'notifications/initialized'},{'jsonrpc':'2.0','id':2,'method':'tools/call','params':{'name':name,'arguments':{**args,'format':'json'}}}]
 env={**os.environ,'BLINDSIGHT_MCP_JSON_ONLY':'1'};o=subprocess.run([sys.executable,'-m','blindsight.mcp_server'],input=''.join(json.dumps(r)+'\n' for r in req),capture_output=True,text=True,check=True,timeout=90,env=env);x=json.loads(o.stdout.splitlines()[-1])['result'];assert not x['isError'];assert x['structuredContent']==json.loads(x['content'][0]['text']);return x['structuredContent']
out=[]
for id in ('equal','character','one-pixel-line','focused','different-size','unrelated'):
 d=rows[id]['salient'];assert cli(id+'.png','--compare-to','base.png')==mcp('compare_images',query=id+'.png',reference='base.png')==d;out.append(dict(case=id,tool='compare_images',sha256=digest(d),all_exact=True))
for id in ('base','character'):
 # Fixed whole input element from original authored DOM, not an OCR-chosen crop.
 edges=[roi[0]/1000,roi[1]/800,roi[2]/1000,roi[3]/800];d=extract(id+'.png',modules=['ocr'],crop=edges).to_json();assert cli(id+'.png','-m','ocr','--crop',*edges)==mcp('inspect_region',source=id+'.png',modules=['ocr'],**dict(zip(('x0','y0','x1','y1'),edges)))==d
 out.append(dict(case=id,tool='inspect_region',sha256=digest(d),ocr_text=d['modules']['ocr']['data']['text'],all_exact=True));print(id,repr(d['modules']['ocr']['data']['text']))
Path('transport.json').write_text(json.dumps(out,indent=2)+'\n');print(len(out),'actual Python CLI strict MCP exact')
