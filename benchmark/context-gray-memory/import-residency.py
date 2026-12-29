"""Diagnose separate-venv file-backed RSS, without attributing cause."""
import sys,subprocess,json,hashlib,resource
from pathlib import Path
P=Path
def file_hash(path):
 h=hashlib.sha256()
 with Path(path).open('rb') as f:
  for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
 return h.hexdigest()
if len(sys.argv)>1 and sys.argv[1]=='worker':
 def snap(label):
  t=P('/proc/self/status').read_text();s=P('/proc/self/smaps_rollup').read_text()
  def val(x,k):return int(next(line.split()[1] for line in x.splitlines() if line.startswith(k+':')))
  return {'label':label,'rss_KiB':val(t,'VmRSS'),'hwm_KiB':val(t,'VmHWM'),'ru_maxrss_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'pss_anon_KiB':val(s,'Pss_Anon'),'pss_file_KiB':val(s,'Pss_File')}
 rows=[snap('initial')]
 import numpy;rows.append(snap('numpy'))
 import cv2;rows.append(snap('opencv'))
 import PIL;rows.append(snap('Pillow'))
 import blindsight;rows.append(snap('blindsight'))
 print(json.dumps({'version':blindsight.__version__,'numpy':numpy.__version__,'opencv':cv2.__version__,'pillow':PIL.__version__,'rows':rows}))
else:
 envs={'baseline':P('grid-study/base/bin/python').absolute(),'candidate':P('gray-release/base/bin/python').absolute()}
 rows={}
 for v,p in envs.items():
  binary=p.parent.parent/'lib/python3.12/site-packages'
  hashes={str(q.relative_to(binary)):file_hash(q) for q in [binary/'cv2/cv2.abi3.so',next((binary/'numpy/_core').glob('_multiarray_umath*.so'))]}
  rows[v]={'binary_hashes':hashes,'repeated_import_snapshots':[json.loads(subprocess.check_output([str(p),'-I',__file__,'worker'],text=True)) for _ in range(2)]}
 assert rows['baseline']['binary_hashes']==rows['candidate']['binary_hashes']
 common={}
 for v,wheel,target in [('baseline','grid-dist/blindsight-0.41.4-py3-none-any.whl','gray-common/old'),('candidate','gray-dist/blindsight-0.41.5-py3-none-any.whl','gray-common/new')]:
  import zipfile
  w=zipfile.ZipFile(wheel);names=[n for n in w.namelist() if n.startswith('blindsight/')]
  assert len(names)==49 and all(w.read(n)==(P(target)/n).read_bytes() for n in names)
  common[v]={'wheel_sha256':file_hash(wheel),'all49_installed_runtime_bytes_equal':True}
 rows['common_target_installation']=common
 rows['initial_observed_after_import_file_PSS_KiB']={'baseline':37371,'candidate':59755}
 rows['initial_observed_after_import_anon_PSS_KiB']={'baseline':21876,'candidate':21872}
 rows['cause']='file-backed residency differs between venv copies before extraction; exact cause not established. Controlled same-interpreter/dependency targets used for primary peak comparison.'
 P('gray-context-study/import-residency-results.json').write_text(json.dumps(rows,indent=2)+'\n')
 print(json.dumps(rows,indent=2))
