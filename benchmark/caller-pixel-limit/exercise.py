"""Small PNGs only; compare actual result and Pillow raster-load calls."""
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
from unittest.mock import patch
import json,struct,warnings
from PIL import Image,PngImagePlugin
import PIL
import blindsight

ROOT=Path(__file__).resolve().parents[2]
def digest(data):
    return sha256(data).hexdigest()
def dimensions(p):
    raw=p.read_bytes()
    assert raw[:16]==b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR"
    return struct.unpack(">II",raw[16:24])
def run():
    a=ROOT/"examples/viewport-overlap/first.png"
    b=ROOT/"examples/viewport-overlap/second.png"
    records=[];old=Image.MAX_IMAGE_PIXELS
    try:
        Image.MAX_IMAGE_PIXELS=None
        with TemporaryDirectory() as tmp:
            t=Path(tmp);q=t/"query.png";s=t/"small.png"
            with Image.open(a) as im:
                im.crop((20,60,180,220)).save(q)
                im.crop((20,60,120,160)).save(s)
            small=t/"small-view.png";wide=t/"wide-query.png"
            Image.new("RGB",(159,200),"white").save(small)
            Image.new("RGB",(257,20),"white").save(wide)
            bad=t/"truncated.png";bad.write_bytes(a.read_bytes()[:24])
            fixtures={p.name:{"sha256":digest(p.read_bytes()),"size":dimensions(p) if p!=bad else None} for p in (a,b,q,s,small,wide,bad)}
            pairs=[
                ("viewport",blindsight.measure_viewport_overlap,a,b),
                ("occ-reference",blindsight.find_occurrences,q,a),
                ("occ-query",blindsight.find_occurrences,q,s),
                ("occ-both",blindsight.find_occurrences,q,q),
                ("own-viewport-cap",blindsight.measure_viewport_overlap,small,small),
                ("own-occ-cap",blindsight.find_occurrences,wide,q),
                ("viewport-mismatch",blindsight.measure_viewport_overlap,a,small),
            ]
            def sample(label,fn,limit):
                Image.MAX_IMAGE_PIXELS=limit
                reads=[]
                orig=PngImagePlugin.PngImageFile.load
                def counted(self,*args,**kwargs):
                    reads.append(tuple(self.size))
                    return orig(self,*args,**kwargs)
                with warnings.catch_warnings(record=True) as caught,patch.object(PngImagePlugin.PngImageFile,"load",counted):
                    warnings.simplefilter("always")
                    row={"case":label,"limit":limit}
                    try:
                        value=fn()
                        if hasattr(value,"to_json"):value=value.to_json()
                        if "source" in value:value={**value,"source":Path(value["source"]).name}
                        row.update(status=value.get("status","descriptor"),reason=value.get("reason"),result=value)
                    except Exception as e:
                        row.update(error=type(e).__name__,message=str(e).replace(tmp,"<tmp>").replace(str(ROOT),"<repo>"))
                    row["warnings"]=[type(x.message).__name__ for x in caught]
                    row["png_load_calls"]=[list(x) for x in reads]
                    records.append(row)
            for name,fn,x,y in pairs:
                area=max(dimensions(x)[0]*dimensions(x)[1],dimensions(y)[0]*dimensions(y)[1])
                for limit in (None,area+1,area,area-1,(area-1)//2):
                    sample(name,lambda:fn(x,y),limit)
            area=dimensions(a)[0]*dimensions(a)[1]
            for name,fn in (("extract",lambda:blindsight.extract(a,modules=["stats"])),
                            ("locate",lambda:blindsight.locate_image(a,b)),
                            ("color",lambda:blindsight.measure_color_regions(a,"#ffffff"))):
                for limit in (None,area,area-1):sample(name,fn,limit)
            sample("truncated-viewport",lambda:blindsight.measure_viewport_overlap(a,bad),None)
            sample("truncated-occurrence",lambda:blindsight.find_occurrences(q,bad),None)
            return {"version":blindsight.__version__,"pillow":PIL.__version__,"fixtures":fixtures,"rows":records}
    finally:Image.MAX_IMAGE_PIXELS=old
if __name__=="__main__":print(json.dumps(run(),indent=2))
