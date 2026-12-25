"""Reproduce source fixtures and the full fresh-process profiling matrix."""
from __future__ import annotations
import argparse,gzip,hashlib,json,os,subprocess,sys,urllib.request
from pathlib import Path
HERE=Path(__file__).resolve().parent
def run(root,installed):
 root=root.resolve();installed=installed.resolve();public=root/'public';public.mkdir(parents=True,exist_ok=True)
 env={**os.environ,'PYTHONPATH':str(installed)}
 def invoke(script,*args):
  return json.loads(subprocess.check_output([sys.executable,str(HERE/script),*map(str,args)],cwd=root,env=env,text=True))
 for row in json.loads((HERE.parent/'photometric-offset/manifest.json').read_text())['sources']:
  if row['id'] not in ('grand-bay','denali','hurricane-season'):continue
  p=public/(row['id']+'.img')
  if not p.exists():p.write_bytes(urllib.request.urlopen(row['url'],timeout=60).read())
  assert hashlib.sha256(p.read_bytes()).hexdigest()==row['source_sha256']
 manifest=invoke('profile.py',root,'--generate');assert manifest==json.loads((HERE/'manifest.json').read_text())
 out=[]
 for r in manifest:
  for op in ('locate','compare'):
   for repeat in range(4):
    args=[root,'--case',r['id'],'--operation',op]
    if repeat==3:args+=['--instrument']
    result=invoke('profile.py',*args);result.update(case=r['id'],repeat=repeat);out.append(result)
  for op in ('sift-detect-only','sift-compute'):
   result=invoke('profile.py',root,'--case',r['id'],'--operation',op);result.update(case=r['id'],repeat=0);out.append(result)
 archived=json.loads(gzip.decompress((HERE/'profiles.json.gz').read_bytes()))
 assert len(out)==len(archived)
 # Runtime evidence must be exact under the recorded versions, not timing/RSS.
 for a,b in zip(out,archived):
  for key in ('case','operation','repeat','digest','result'):
   assert a[key]==b[key],(a['case'],a['operation'],key)
 (root/'replayed-profiles.json').write_text(json.dumps(out))
 print(len(out),'profile outputs match archived results; fresh timings and RSS recorded')
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('installed',type=Path);a=p.parse_args();run(a.root,a.installed)
