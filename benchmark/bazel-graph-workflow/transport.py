import hashlib,json,subprocess,sys,os
from pathlib import Path
from blindsight import extract
from measure import freeze
mods=['diagram','containment','scoped_diagram','ocr']
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def cli(path):return json.loads(subprocess.run([sys.executable,'-m','blindsight',path,'-m',','.join(mods),'--ocr-word-extents','--ocr-word-limit','2000','-f','json'],capture_output=True,text=True,check=True,timeout=90).stdout)
def mcp(path):
 req=[{'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':'2025-06-18','capabilities':{},'clientInfo':{'name':'public-graph-replay','version':'1'}}},{'jsonrpc':'2.0','method':'notifications/initialized'},{'jsonrpc':'2.0','id':2,'method':'tools/call','params':{'name':'describe_image','arguments':{'source':path,'modules':mods,'ocr_word_extents':True,'ocr_word_limit':2000,'format':'json'}}}]
 e={**os.environ,'BLINDSIGHT_MCP_JSON_ONLY':'1'};r=subprocess.run([sys.executable,'-m','blindsight.mcp_server'],input=''.join(json.dumps(x)+'\n' for x in req),capture_output=True,text=True,check=True,timeout=90,env=e);d=json.loads(r.stdout.splitlines()[-1])['result'];assert not d['isError'];assert d['structuredContent']==json.loads(d['content'][0]['text']);return d['structuredContent']
rows=json.load(open('results.json'));proof=[];transport=[]
for c,r in zip(freeze['variants'],rows):
 d=r['descriptor'];assert cli(c['path'])==mcp(c['path'])==d;transport.append(dict(case=c['id'],sha256=digest(d),all_exact=True));g=d['modules']['diagram']['data'];contain=d['modules']['containment']['data'];scoped=d['modules']['scoped_diagram']['data']
 compact={k:v for k,v in r.items() if k not in ('descriptor','word_evidence')};compact.update(descriptor_sha256=digest(d),actual_graph=g,containment_frame_count=len(contain['frames']),scope_count=len(scoped['scopes']),ocr_text=d['modules']['ocr']['data']['text'],word_groups=r['word_evidence']['groups']);proof.append(compact)
Path('proof.json').write_text(json.dumps(proof,indent=2)+'\n');Path('transport.json').write_text(json.dumps(transport,indent=2)+'\n');print('3 exact installed full descriptor CLI/strict MCP results')
