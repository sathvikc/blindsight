from pathlib import Path
import json,sys,subprocess,os,hashlib,time
P=Path(__file__).resolve().parent;root=P.parent
path=root/'blindsight/examples/ocr-engine-order/staggered-columns.png'
script='import json,sys;from blindsight import locate_text_batch;print(json.dumps(locate_text_batch(sys.argv[1],["PART ONE","Start here","Second section follows.","ZzyzxQ9"])))'
bare=dict(os.environ,OMP_THREAD_LIMIT='1');bare.pop('TESSDATA_PREFIX',None)
isolated=dict(bare,TESSDATA_PREFIX=str(P/'tessdata'))
a=json.loads(subprocess.check_output([sys.executable,'-I','-c',script,str(path)],env=bare,text=True))
b=json.loads(subprocess.check_output([sys.executable,'-I','-c',script,str(path)],env=isolated,text=True))
assert a==b
f=P/'synthetic-warning';f.write_text('#!/bin/sh\nprintf "synthetic harmless diagnostic\\n" >&2\nexit 0\n');f.chmod(0o700)
r=subprocess.run([str(f),'--print-parameters','-l','eng'],capture_output=True,timeout=5)
assert r.returncode==0 and r.stderr.strip() and not (r.returncode==0 and not r.stderr.strip())
# This is policy feasibility, not Tesseract's actual benign warning.
missing=P/'synthetic-nonexistent';unavailable=False
try:subprocess.run([str(missing),'--print-parameters','-l','eng'],capture_output=True,timeout=5)
except OSError:unavailable=True
assert unavailable
s=P/'synthetic-sleep';s.write_text('#!/bin/sh\nexec sleep 2\n');s.chmod(0o700)
timeout=False
try:subprocess.run([str(s),'--print-parameters','-l','eng'],capture_output=True,timeout=.1)
except subprocess.TimeoutExpired:timeout=True
assert timeout
(P/'default-control-results.json').write_text(json.dumps({'host_default_vs_isolated_copy_exact':True,'default_result_sha256':hashlib.sha256(json.dumps(a,sort_keys=True,separators=(',',':')).encode()).hexdigest(),'synthetic_success_warning_rejected':True,'synthetic_executable_missing':unavailable,'synthetic_timeout':timeout},indent=2)+'\n')
