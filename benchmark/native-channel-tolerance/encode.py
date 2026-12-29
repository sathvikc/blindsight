"""Freeze actual codec outputs before computing any difference."""
from pathlib import Path
import json,hashlib
from PIL import Image
P=Path(__file__).resolve().parent;O=P/'rasters';f=json.loads((P/'freeze.json').read_text());sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
rows=[]
for source in f['sources']:
 for v in source['captures']:
  original=O/v['raster'];assert sha(original)==v['sha256']
  if v['mode'] not in ('base','text-edit','accent-line','subtle-line','strong-fill'):continue
  for c in f['codec_modes']:
   mode=c['type'].lower()+str(c['quality']);dst=O/f"{original.stem}-{mode}.{mode[:-2]}"
   with Image.open(original) as im:
    im=im.convert('RGB');im.save(dst,format=c['type'],**{k:z for k,z in c.items() if k!='type'})
   rows.append(dict(source=source['id'],original=v['mode'],codec=mode,file=dst.name,sha256=sha(dst),bytes=dst.stat().st_size,options=c))
(P/'encoded-freeze.json').write_text(json.dumps({'capture_freeze_sha256':sha(P/'freeze.json'),'outputs':rows},indent=2)+'\n')
print('encoded freeze',sha(P/'encoded-freeze.json'),len(rows))
