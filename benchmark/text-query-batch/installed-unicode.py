"""Actual installed CLI argument limits with escaped non-BMP characters."""
import json, subprocess, sys
from pathlib import Path
from blindsight import locate_text_batch
P=Path(__file__).resolve().parent
p=P.parent/'blindsight/examples/ocr-engine-order/staggered-columns.png'
q=['😀'*512]*8; j=json.dumps(q); exe=Path(sys.executable).parent/'blindsight'
a=json.loads(subprocess.check_output([str(exe),str(p),'--locate-texts',j,'-f','json'],text=True))
assert a==locate_text_batch(p,q)
bad=j+' '*65536
r=subprocess.run([str(exe),'/never-read','--locate-texts',bad,'-f','json'],capture_output=True,text=True)
assert r.returncode and '64 KiB' in r.stderr and 'never-read' not in r.stderr
(P/'candidate-unicode-results.json').write_text(json.dumps({'query_count':len(q),'characters_each':len(q[0]),'escaped_valid_json_bytes':len(j.encode()),'oversized_json_bytes':len(bad.encode()),'installed_cli_python_exact':True,'oversize_rejected_before_source':True,'error':r.stderr.strip()},indent=2)+'\n')
