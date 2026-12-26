"""Prepare and verify metadata-free holdout images from hashed source bytes."""
from __future__ import annotations
import argparse, json, sys
from io import BytesIO
from pathlib import Path
from random import Random
from PIL import Image, ImageOps, ImageDraw
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from prepare import digest,json_text,read_json
from prepare import canonical as pilot_canonical

def canonical(source):
    if source.format=="GIF" and getattr(source,"n_frames",1)==1:
        return pilot_canonical(source.convert("RGBA"))
    return pilot_canonical(source)

def control(kind):
    if kind=="blank": return Image.new("RGB",(192,192),"white")
    if kind=="tiles":
        im=Image.new("RGB",(16,16)); vals=["#6c367e"]*128+["#e6b038"]*128
        Random(914266).shuffle(vals)
        for i,v in enumerate(vals): ImageDraw.Draw(im).point((i%16,i//16),fill=v)
        return im.resize((192,192),Image.Resampling.NEAREST)
    im=Image.new("RGB",(192,192),"#dedede")
    d=ImageDraw.Draw(im)
    if kind=="occlusion":
        d.rectangle((65,50,127,167),fill="#282828")
        d.rectangle((30,24,160,140),fill="#8c8c8c")
    elif kind=="two_disks":
        d.ellipse((20,55,81,116),fill="#c82f42")
        d.ellipse((111,55,172,116),fill="#2070b4")
    else: raise ValueError(kind)
    return im

def build(rawdir,out):
    out.mkdir(parents=True,exist_ok=True)
    result={}
    for r in read_json(HERE/"sources.json"):
        case=r["id"]
        if "synthetic" in r: im=control(r["synthetic"])
        else:
            raw=(rawdir/f"{case}.src").read_bytes()
            assert digest(raw)==r["source_sha256"],case
            with Image.open(BytesIO(raw)) as source:
                assert list(source.size)==r["encoded_size"],case
                im=canonical(source)
        f=BytesIO(); im.save(f,format="PNG",compress_level=6); data=f.getvalue()
        (out/f"{case}.png").write_bytes(data)
        result[case]={"png_sha256":digest(data),"rgb_sha256":digest(im.tobytes()),"size":list(im.size)}
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("rawdir",type=Path);p.add_argument("out",type=Path);p.add_argument("--freeze",action="store_true");a=p.parse_args()
    f=HERE/"frozen.json"
    if a.freeze and f.exists(): p.error("already frozen")
    hashes={n:digest((HERE/n).read_bytes()) for n in ("sources.json","labels.json","semantic_grid.py","prepare_holdout.py")}
    hashes["pilot_represent.py"]=digest((HERE.parent/"represent.py").read_bytes())
    result={"hashes":hashes,"inputs":build(a.rawdir,a.out)}
    if a.freeze: f.write_text(json_text(result),encoding="ascii")
    else: assert result==read_json(f),"freeze mismatch"
    print(len(result["inputs"]),digest(f.read_bytes()))
if __name__=="__main__":main()
