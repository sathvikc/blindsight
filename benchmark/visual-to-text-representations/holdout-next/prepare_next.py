"""Recreate exact canonical source images using the original pilot normalizer."""
from pathlib import Path
import hashlib,json,sys,io
import fitz
from PIL import Image,ImageDraw
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from prepare import canonical,digest,json_text
def control(n):
    im=Image.new('RGB',(220,180),'#f4f4ef');d=ImageDraw.Draw(im)
    if n=='clip':d.rectangle((106,45,219,140),fill='#f08025')
    elif n=='covered':
        d.rectangle((34,64,185,119),fill='#3554aa')
        d.rectangle((83,30,146,148),fill='#818181')
    elif n=='three':
        for l,t in [(30,110),(90,70),(150,30)]:d.rectangle((l,t,l+35,155),fill='#222222')
    elif n=='diagonal':
        d.ellipse((125,18,195,88),fill='#267c38');d.rectangle((21,100,91,160),fill='#8039a2')
    else:raise ValueError(n)
    return im
def main():
    raw,out=map(Path,sys.argv[1:3]);out.mkdir(parents=True,exist_ok=True)
    freeze_mode='--freeze' in sys.argv[3:]
    manifest={}
    for s in json.loads((HERE/'sources.json').read_text()):
        k=s['id']
        if 'synthetic' in s:im=control(s['synthetic'])
        else:
            p=raw/s['file'];b=p.read_bytes();assert digest(b)==s['source_sha256'],k
            if p.suffix=='.svg':
                with fitz.open(stream=b,filetype='svg') as d:
                    page=d[0];pix=page.get_pixmap(matrix=fitz.Matrix(960/page.rect.width,960/page.rect.width),alpha=False)
                    im=canonical(Image.frombytes('RGB',(pix.width,pix.height),pix.samples))
            else:
                with Image.open(io.BytesIO(b)) as src:
                    assert list(src.size)==s['encoded_size'],k
                    im=canonical(src)
        buf=io.BytesIO();im.save(buf,format='PNG',compress_level=6);data=buf.getvalue()
        (out/f'{k}.png').write_bytes(data)
        manifest[k]=dict(png_sha256=digest(data),rgb_sha256=digest(im.tobytes()),size=list(im.size))
    hashes={k:digest((HERE/k).read_bytes()) for k in ['PROTOCOL.md','sources.json','labels.json','prepare_next.py','generate_next.py','score_next.py']}
    hashes.update({f'original/{k}':digest((HERE.parent/k).read_bytes()) for k in ('represent.py','prepare.py','generate.py')})
    rec={'hashes':hashes,'inputs':manifest,'versions':{'pillow':Image.__version__,'mupdf':fitz.VersionBind}}
    dest=HERE/'frozen.json'
    if freeze_mode:
      assert not dest.exists();dest.write_text(json_text(rec),encoding='ascii')
    else:assert rec==json.loads(dest.read_text())
    print(len(manifest),digest(dest.read_bytes()))
if __name__=='__main__':main()
