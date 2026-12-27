"""Recreate the frozen public inputs; stop on changed bytes."""
from pathlib import Path
import hashlib,json,sys,urllib.request
from PIL import Image
import pillow_heif
HERE=Path(__file__).resolve().parent
root=Path(sys.argv[1]);images=root/'images';images.mkdir(parents=True,exist_ok=True)
rows=json.loads((HERE/'frozen.json').read_text())
def get(url):
    req=urllib.request.Request(url,headers={'User-Agent':'BlindSight evaluation research (github.com/sathvikc/blindsight)'})
    with urllib.request.urlopen(req,timeout=120) as response:return response.read()
manifest=get('https://heic.fyi/samples/manifest.json')
(root/'manifest-upstream.json').write_bytes(manifest)
for row in rows:
    p=images/row['file']
    if p.exists():
        assert hashlib.sha256(p.read_bytes()).hexdigest()==row['sha256']
        continue
    if row['origin']=='literal-control':
        pillow_heif.register_heif_opener(thumbnails=False,depth_images=False,aux_images=False,decode_threads=1)
        first,primary,last=[Image.new('RGB',(64,48),rgb) for rgb in ((240,10,10),(10,240,10),(10,10,240))]
        first.save(p,save_all=True,append_images=[primary,last],primary_index=1,quality=-1,chroma=444)
        b=p.read_bytes()
    else:
        b=get(row['asset_url']);p.write_bytes(b)
    assert hashlib.sha256(b).hexdigest()==row['sha256'],row['file']
print('All frozen source bytes exact.')
