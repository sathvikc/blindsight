"""Freeze controlled placements of hash-checked public rasters; no inference."""
import hashlib
import json
import sys
from pathlib import Path
from PIL import Image, ImageDraw

HERE = Path(__file__).parent
src, dest, manifest = map(Path, sys.argv[1:])
dest.mkdir(parents=True, exist_ok=True)

def sha(data):
    return hashlib.sha256(data).hexdigest()

rows = []
def record(name, image, kind, source, truth, color=None, jpeg=False):
    path = dest / (name + ('.jpg' if jpeg else '.png'))
    image.save(path, **({"quality":85,"subsampling":2} if jpeg else {}))
    with Image.open(path) as decoded:
        rows.append(dict(id=name,file=path.name,kind=kind,source=source,
            size=list(decoded.size),mode=decoded.mode,truth=truth,color=color,
            sha256=sha(path.read_bytes()),pixel_sha256=sha(decoded.tobytes())))

def pad(im,border,color):
    l,t,r,b=border
    w,h=im.size
    out=Image.new("RGBA" if len(color)==4 else "RGB",(w+l+r,h+t+b),color)
    out.paste(im.convert(out.mode),(l,t))
    return out,[l,t,l+w,t+h]

sources=sorted(json.loads((HERE/'sources.json').read_text()),key=lambda x:x['id'])
for item in sources:
    key=item['id']
    data=(src/key).read_bytes()
    assert sha(data)==item['sha256'],key
    with Image.open(src/key) as original:
        im=original.convert('RGB')
        im.thumbnail((640,640),Image.Resampling.LANCZOS)
    w,h=im.size
    record(key+'-source',im,'raw',key,[0,0,w,h])
    for name,border,color in [
        ('black',(0,23,0,31),(0,0,0)),
        ('white',(24,0,28,0),(255,255,255)),
        ('blue',(17,29,33,13),(42,93,150)),
        ('alpha',(21,16,13,27),(231,3,97,0))]:
        out,box=pad(im,border,color)
        record(key+'-'+name,out,name,key,box,list(color))
        if name=='black':
            record(key+'-jpeg',out,'jpeg',key,box,list(color),jpeg=True)
            if key==sources[0]['id']:
                record('control-identical-intent',out,'negative',key,[0,0,*out.size],list(color))
    if key!=sources[0]['id']:
        continue
    full=[0,0,w,h]
    record('control-blank-black',Image.new('RGB',im.size),'empty',key,None)
    record('control-empty-alpha',Image.new('RGBA',im.size,(9,238,31,0)),'empty',key,None)
    point=Image.new('RGBA',im.size,(0,0,0,0));point.putpixel((w//2,h//2),(255,0,0,1))
    record('control-alpha-point',point,'alpha-control',key,[w//2,h//2,w//2+1,h//2+1])
    a=im.copy(); ImageDraw.Draw(a).rectangle((0,0,w-1,29),fill=(0,0,0))
    record('control-layout-band',a,'negative',key,full)
    a,box=pad(im,(0,23,0,31),(0,0,0));a.putpixel((w//2,0),(255,0,0))
    record('control-edge-marker',a,'negative',key,[0,0,*a.size])
    a,box=pad(im,(0,23,0,31),(0,0,0));a.putpixel((w//2,0),(5,5,5))
    record('control-near-marker',a,'negative',key,[0,0,*a.size])
    a,box=pad(im,(0,11,0,13),(0,0,0));a,outer=pad(a,(0,23,0,31),(0,0,0))
    record('control-nested',a,'nested',key,outer,[0,0,0])
    a,box=pad(im,(0,23,0,31),(0,0,0));ImageDraw.Draw(a).rectangle((0,0,w-1,22),fill=(90,30,10))
    record('control-unlike-bars',a,'heterogeneous',key,box)
    a=Image.new('RGB',im.size,(42,93,150));a.paste(im.crop((0,30,w,h)),(0,30))
    ImageDraw.Draw(a).line((0,0,w-1,0),fill=(255,20,30),width=1)
    record('control-edge-touch',a,'negative',key,full)
manifest.write_text(json.dumps(rows,indent=2)+'\n')
print(len(rows),sha(manifest.read_bytes()))
