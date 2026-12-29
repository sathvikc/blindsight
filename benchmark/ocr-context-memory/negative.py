"""Predeclared missing-reader, missing/corrupt source and unsupported selector controls."""
from pathlib import Path
import json,subprocess,sys
P=Path(__file__).resolve().parent;root=P.parent
base=str((root/'text-batch-release/base/bin/python').absolute());ocr=str((root/'text-batch-release/ocr/bin/python').absolute())
corrupt=P/'corrupt.png';corrupt.write_bytes(b'\x89PNG\r\n\x1a\nnot an actual image')
plans=[
 ('missing-reader','adoption-study/rasters/ui-before.png',{},base),
 ('missing-source','ocr-context-study/does-not-exist.png',{},ocr),
 ('corrupt-source','ocr-context-study/corrupt.png',{},ocr),
 ('invalid-display-selector','blindsight/examples/animation-frames/status.gif',{'frame_index':2,'coordinate_frame':'display'},ocr),
 ('invalid-icc-gif','blindsight/examples/animation-frames/status.gif',{'color_mode':'icc-srgb'},ocr),
 ('invalid-page','blindsight/examples/animation-frames/status.gif',{'page_index':0},ocr),
]
rows=[]
for id,path,opts,exe in plans:
 vals=[]
 for v in ['baseline','skip-working']:
  r=subprocess.run([exe,'-I',str(P/'measure.py'),'worker',v,id,str(root/path),json.dumps(opts)],capture_output=True,text=True)
  if r.returncode:row={'id':id,'variant':v,'error':r.stderr.splitlines()[-1].replace(str(root)+'/', '')}
  else:row=json.loads(r.stdout)
  vals.append(row);rows.append(row)
 if 'error' in vals[0]:assert vals[0]['error']==vals[1]['error']
 else:assert vals[0]['digest']==vals[1]['digest'] and vals[0]['text_digest']==vals[1]['text_digest'] and not vals[0]['available'] and not vals[1]['available']
 print(id,vals[0].get('error','same unavailable'),flush=True)
(P/'negative-results.json').write_text(json.dumps(rows,indent=2)+'\n')
