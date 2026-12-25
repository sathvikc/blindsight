"""Verify installed candidate wheel changes and real Python/CLI/MCP payloads."""
from __future__ import annotations
import argparse,hashlib,json,os,subprocess,sys,zipfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
IDS=('ui-duplicate-441','ui-duplicate-875','synthetic-panel-1043-duplicate','yellowstone-unique','appalachian-near-distractor','virtual-campus-jpeg','resized-duplicate','anchor-cap')
def run(root,base,candidate):
 expected={r['id']:r for r in json.loads((root/'installed-candidate.json').read_text())}
 manifest={r['id']:r for r in json.loads((HERE/'manifest.json').read_text())['cases']}
 env={**os.environ,'PYTHONPATH':str(candidate.resolve())};scripts=candidate.resolve()/'bin';out={}
 def command(argv,request=None):return subprocess.run(list(map(str,argv)),cwd=root,env=env,input=request,text=True,capture_output=True,check=True).stdout
 for id in IDS:
  row=manifest[id];q=(root/'cases'/row['query']).resolve();r=(root/'cases'/row['reference']).resolve()
  for name,op,flag,renderer,module in [('locate_image','locate','--locate-in','render_location','image_relation'),('compare_images','compare','--compare-to','render_changes','image_changes')]:
   code=f'import sys,json;from blindsight import {name};from blindsight.{module} import {renderer};r={name}(sys.argv[1],sys.argv[2]);print(json.dumps([r,{renderer}(r)]))'
   result,rendered=json.loads(command([sys.executable,'-c',code,q,r]));assert result==expected[id][op]
   for fmt in ('json','text'):
    val=command([scripts/'blindsight',q,flag,r,'-f',fmt]).rstrip('\n');assert (json.loads(val)==result if fmt=='json' else val==rendered)
    req={'jsonrpc':'2.0','id':1,'method':'tools/call','params':{'name':name,'arguments':{'query':str(q),'reference':str(r),'format':fmt}}}
    response=json.loads(command([scripts/'blindsight-mcp'],json.dumps(req)+'\n'))['result'];assert not response.get('isError')
    val=response['content'][0]['text'];assert (json.loads(val)==result if fmt=='json' else val==rendered)
   out[id+':'+name]=hashlib.sha256(json.dumps([result,rendered],sort_keys=True).encode()).hexdigest()
 return out
def wheels(basewheel,candidatewheel):
 with zipfile.ZipFile(basewheel) as a,zipfile.ZipFile(candidatewheel) as b:
  def normalized(z):return {n.split('.dist-info/',1)[1] if '.dist-info/' in n else n:z.read(n) for n in z.namelist()}
  x,y=normalized(a),normalized(b);assert set(x)==set(y)
  changes=sorted(n for n in x if x[n]!=y[n]);assert set(changes)=={'METADATA','RECORD','blindsight/__init__.py','blindsight/image_relation.py','blindsight/image_changes.py'}
 return {'members':len(x),'changed_normalized_members':changes,'baseline_wheel_sha256':hashlib.sha256(basewheel.read_bytes()).hexdigest(),'candidate_wheel_sha256':hashlib.sha256(candidatewheel.read_bytes()).hexdigest()}
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('baseline',type=Path);p.add_argument('candidate',type=Path);p.add_argument('basewheel',type=Path);p.add_argument('candidatewheel',type=Path);a=p.parse_args()
 out=run(a.root.resolve(),a.baseline,a.candidate);print(json.dumps({'operation_pairs':len(out),'installed_api_cli_mcp_match':True,'digests':out,'wheel':wheels(a.basewheel,a.candidatewheel)},indent=2))
