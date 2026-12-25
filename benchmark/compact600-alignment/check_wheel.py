"""Verify supported old entry points from two actual installed wheels."""
from __future__ import annotations
import argparse,hashlib,json,os,subprocess,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
IDS=('equipment-rotation','gemsc-small','satellites-crop','environment-diagram-quarter','duplicate-12982','ui-duplicate-441','ui-duplicate-875')
def check(root,target):
 env={**os.environ,'PYTHONPATH':str(target.resolve())};scripts=target.resolve()/'bin'
 rows={r['id']:r for r in json.loads((HERE/'manifest.json').read_text())['cases']}
 def tool(code,*args):return subprocess.check_output([sys.executable,'-c',code,*args],cwd=root,env=env,text=True)
 def command(script,*args,input=None):return subprocess.run([str(scripts/script),*args],cwd=root,env=env,text=True,input=input,capture_output=True,check=True).stdout
 out={}
 for id in IDS:
  v=rows[id];q=str((root/'cases'/v['query']).resolve());r=str((root/'cases'/v['reference']).resolve())
  for name,flag,renderer in [('locate_image','--locate-in','render_location'),('compare_images','--compare-to','render_changes')]:
   module='image_relation' if name=='locate_image' else 'image_changes'
   code=f'import json,sys;from blindsight import {name};from blindsight.{module} import {renderer};r={name}(sys.argv[1],sys.argv[2]);print(json.dumps([r,{renderer}(r)]))'
   expected,rendered=json.loads(tool(code,q,r))
   for fmt in ('json','text'):
    raw=command('blindsight',q,flag,r,'-f',fmt).rstrip('\n')
    assert (json.loads(raw)==expected if fmt=='json' else raw==rendered),(id,name,fmt)
    request={'jsonrpc':'2.0','id':1,'method':'tools/call','params':{'name':name,'arguments':{'query':q,'reference':r,'format':fmt}}}
    response=json.loads(command('blindsight-mcp',input=json.dumps(request)+'\n'))['result'];assert not response.get('isError')
    text=response['content'][0]['text'];assert (json.loads(text)==expected if fmt=='json' else text==rendered),(id,name,fmt)
   out[id+':'+name]=hashlib.sha256(json.dumps([expected,rendered],sort_keys=True).encode()).hexdigest()
 return out
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('baseline',type=Path);p.add_argument('archive',type=Path);a=p.parse_args();a.root=a.root.resolve()
 x=check(a.root,a.baseline);y=check(a.root,a.archive);assert x==y
 print(json.dumps({'selected_pairs':len(IDS),'operation_pairs':len(x),'all_api_cli_mcp_match':True,'digests':x},indent=2))
