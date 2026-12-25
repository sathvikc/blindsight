"""Check exact packaged bytes and actual old pairwise entry points."""
from __future__ import annotations
import argparse,gzip,hashlib,json,os,subprocess,sys,zipfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
def check(root,baseline,archive):
 base=list((root/'base-wheel').glob('*.whl'))[0];after=list((root/'archive-wheel').glob('*.whl'))[0]
 with zipfile.ZipFile(base) as a,zipfile.ZipFile(after) as b:
  assert sorted(a.namelist())==sorted(b.namelist())
  assert all(a.read(n)==b.read(n) for n in a.namelist())
  member_count=len(a.namelist())
 rows=json.loads((HERE/'manifest.json').read_text());profiles=json.loads(gzip.decompress((HERE/'profiles.json.gz').read_bytes()))
 expected={(r['case'],r['operation']):r['result'] for r in profiles if r['operation'] in ('locate','compare') and r['repeat']==0}
 allout=[]
 for target in (baseline.resolve(),archive.resolve()):
  env={**os.environ,'PYTHONPATH':str(target)};scripts=target/'bin';out={}
  def command(argv,req=None):return subprocess.run(list(map(str,argv)),cwd=root,env=env,input=req,text=True,capture_output=True,check=True).stdout
  for row in rows:
   q=(root/'pairs'/row['query']).resolve();r=(root/'pairs'/row['reference']).resolve()
   for op,func,flag,renderer,module in [('locate','locate_image','--locate-in','render_location','image_relation'),('compare','compare_images','--compare-to','render_changes','image_changes')]:
    code=f'import sys,json;from blindsight import {func};from blindsight.{module} import {renderer};r={func}(sys.argv[1],sys.argv[2]);print(json.dumps([r,{renderer}(r)]))'
    result,text=json.loads(command([sys.executable,'-c',code,q,r]))
    assert result==expected[row['id'],op]
    for fmt in ('json','text'):
     v=command([scripts/'blindsight',q,flag,r,'-f',fmt]).rstrip('\n')
     assert (json.loads(v)==result if fmt=='json' else v==text)
     request={'jsonrpc':'2.0','id':1,'method':'tools/call','params':{'name':func,'arguments':{'query':str(q),'reference':str(r),'format':fmt}}}
     response=json.loads(command([scripts/'blindsight-mcp'],json.dumps(request)+'\n'))['result'];assert not response.get('isError')
     val=response['content'][0]['text'];assert (json.loads(val)==result if fmt=='json' else val==text)
    out[row['id']+':'+op]=hashlib.sha256(json.dumps([result,text],sort_keys=True).encode()).hexdigest()
  allout.append(out)
 assert allout[0]==allout[1]
 return {'wheel_members':member_count,'all_members_identical':True,'base_wheel_sha256':hashlib.sha256(base.read_bytes()).hexdigest(),'archive_wheel_sha256':hashlib.sha256(after.read_bytes()).hexdigest(),'operation_pairs':len(allout[0]),'installed_api_cli_mcp_parity':True,'digests':allout[0]}
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('baseline',type=Path);p.add_argument('archive',type=Path);a=p.parse_args()
 print(json.dumps(check(a.root.resolve(),a.baseline,a.archive),indent=2))
