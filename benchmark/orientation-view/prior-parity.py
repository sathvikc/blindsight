import hashlib,json,sys
from pathlib import Path
import cv2
from blindsight import extract,__version__
cv2.setNumThreads(1)
rows=[]
for p in sorted((Path.cwd().parent/'blind-orientation/examples/images').glob('*')):
 if p.suffix.lower() not in ('.jpg','.png'):continue
 d=extract(str(p.resolve()));v=d.to_json()
 h=lambda obj:hashlib.sha256(json.dumps(obj,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
 rows.append(dict(id=p.name,visual={k:h(x) for k,x in v['modules'].items() if k!='exif'},source_orientation=v.get('source_orientation'),json=h(v),text=hashlib.sha256(d.to_text().encode()).hexdigest()))
print(json.dumps(dict(version=__version__,rows=rows),indent=2))
