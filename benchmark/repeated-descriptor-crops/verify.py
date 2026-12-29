import hashlib,json,os,subprocess,sys
from pathlib import Path
from PIL import Image
import numpy as np
from measure import freeze,normalized,direct,manual,reduced

def digest(d):return hashlib.sha256(json.dumps(d,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def cli(*args):return json.loads(subprocess.run([sys.executable,'-m','blindsight',*map(str,args),'-f','json'],capture_output=True,text=True,check=True,timeout=90).stdout)
def mcp(source,box):
 req=[{'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':'2025-06-18','capabilities':{},'clientInfo':{'name':'crop-replay','version':'1'}}},{'jsonrpc':'2.0','method':'notifications/initialized'},{'jsonrpc':'2.0','id':2,'method':'tools/call','params':{'name':'inspect_region','arguments':{'source':source,**dict(zip(('x0','y0','x1','y1'),box)),'modules':['ocr','stats','colors'],'ocr_word_limit':2000,'ocr_word_extents':True,'format':'json'}}}]
 env={**os.environ,'BLINDSIGHT_MCP_JSON_ONLY':'1'}
 o=subprocess.run([sys.executable,'-m','blindsight.mcp_server'],input=''.join(json.dumps(x)+'\n' for x in req),capture_output=True,text=True,check=True,timeout=90,env=env)
 result=json.loads(o.stdout.splitlines()[-1])['result'];assert not result['isError']; assert result['structuredContent']==json.loads(result['content'][0]['text']);return result['structuredContent']

proof=json.load(open('results.json'));compact=[];transports=[]
for c,result in zip(freeze['sources'],proof):
 direct_light=direct(c,['stats','colors']);manual_light=manual(c,['stats','colors']);rows=[]
 with Image.open(c['path']) as im:
  for i,(target,row,x,y) in enumerate(zip(c['targets'],result['targets'],direct_light,manual_light)):
   original=row['local_descriptor'];assert reduced(x)==reduced(y)
   assert x['modules']=={k:v for k,v in original['modules'].items() if k in ('stats','colors')}
   rgb=np.asarray(im.crop(tuple(target['box'])));expected={ch:{'mean':round(float(rgb[...,i].mean()),1),'std':round(float(rgb[...,i].std()),1)} for i,ch in enumerate('rgb')}
   assert x['modules']['stats']['data']['channels']==expected
   coords=normalized(target['box'],*c['size']);assert x['region']['box_pixels']==target['box']
   if (c['id']=='document' and i in (4,6)) or (c['id']=='ui' and i in (0,2,7)):
    cmd=cli(c['path'],'-m','ocr,stats,colors','--ocr-word-limit',2000,'--ocr-word-extents','--crop',*coords)
    assert cmd==mcp(c['path'],coords)==original
    transports.append(dict(id=c['id'],target=target['text'],sha256=digest(original),all_exact=True))
   data=original['modules']['ocr']['data']
   rows.append(dict(truth=target,full_selected=row['full_selected'],local=row['local'],full_exact=row['full_exact'],local_exact=row['local_exact'],local_pass=data['pass'],local_confidence=data['confidence'],local_word_count=data['word_count'],local_descriptor_sha256=digest(original),manual_nonprovenance_sha256=digest(reduced(original)),light_descriptor_sha256=digest(x),native_region=x['region'],actual_channel_stats=expected,manual_equal_except_source_region=True))
 full=result['full'];data=full['modules']['ocr']['data']
 compact.append(dict(id=c['id'],full_ocr_text=data['text'],full_word_count=data['word_count'],full_returned_extents=len(data['word_extents']),full_ocr_pass=data['pass'],full_descriptor_sha256=digest(full),original_direct_counts=result['original_direct_counts'],manual_once_counts=result['manual_once_counts'],targets=rows))
Path('proof.json').write_text(json.dumps(compact,indent=2)+'\n');Path('transport.json').write_text(json.dumps(transports,indent=2)+'\n');print('15 exact manual/lightweight/stat oracle controls, 5 exact installed CLI/MCP cases')
