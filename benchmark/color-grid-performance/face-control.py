import ast,cv2,numpy as np,json,hashlib,time
from pathlib import Path
import blindsight
from blindsight.modules import colors
for node in ast.parse(Path('performance-next/measure.py').read_text()).body:
 if isinstance(node,ast.FunctionDef) and node.name=='cv_hist':exec(compile(ast.Module(body=[node],type_ignores=[]),'measure.py','exec'))
original=colors._cell_dominant;cv2.setNumThreads(1)
cases=[]
for label,fn in [('baseline',original),('opencv',cv_hist),('opencv',cv_hist),('baseline',original)]:
 colors._cell_dominant=fn;d=blindsight.extract('palette-study/inputs/photo.jpg');d.source='input';j=d.to_json()
 row={'variant':label,'threads':cv2.getNumThreads(),'faces':j['modules']['faces']['data'],'json_sha256':hashlib.sha256(json.dumps(j,sort_keys=True,separators=(',',':')).encode()).hexdigest(),'text_sha256':hashlib.sha256(d.to_text().encode()).hexdigest()}
 cases.append(row);print(row,flush=True)
assert len({r['json_sha256'] for r in cases})==len({r['text_sha256'] for r in cases})==1
Path('performance-next/face-control.json').write_text(json.dumps(cases,indent=2)+'\n')
