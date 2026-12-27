"""Freeze public selected-page RGB digests using an independent CLI before candidate."""
import hashlib,json,subprocess,sys
from pathlib import Path
from time import perf_counter
HERE=Path(__file__).parent
src,ref,out=map(Path,sys.argv[1:]);ref.mkdir(parents=True,exist_ok=True)
rows=[]
for s in json.loads((HERE/'sources.json').read_text()):
    path=src/(s['id']+'.tif')
    assert hashlib.sha256(path.read_bytes()).hexdigest()==s['sha256']
    for i in s['indices']:
        spec=f"{path}[{i}]"
        start=perf_counter()
        # IM uses TIFF scene selection; do not enumerate or write other pages.
        p=subprocess.run(['magick','-limit','memory','128MiB','-limit','map','256MiB',spec,'-auto-orient','-alpha','off','-depth','8','-define','png:color-type=2',str(ref/f"{s['id']}-{i}.png")],check=True,capture_output=True,timeout=90)
        from PIL import Image
        with Image.open(ref/f"{s['id']}-{i}.png") as im:
            assert im.mode=='RGB'
            rows.append(dict(id=s['id'],index=i,size=list(im.size),reference_rgb_sha256=hashlib.sha256(im.tobytes()).hexdigest(),reference_png_sha256=hashlib.sha256((ref/f"{s['id']}-{i}.png").read_bytes()).hexdigest(),reference_seconds=round(perf_counter()-start,5)))
        print(s['id'],i,rows[-1]['reference_rgb_sha256'],flush=True)
out.write_text(json.dumps(rows,indent=2)+'\n')
