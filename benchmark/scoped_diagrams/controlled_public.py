"""Post-hoc controlled framing of a known public-domain diagram.

Not part of confirmation accuracy: the original was already known to work.
The only intervention is adding one or two enclosing outlines around the
same unchanged raster. Measure loss/recovery of the known graph.
"""
from pathlib import Path
from urllib.request import Request,urlopen
import hashlib
import json
import subprocess
import sys
from PIL import Image,ImageDraw
from blindsight import extract

HERE=Path(__file__).resolve().parent


def run(root,mode):
    root.mkdir(parents=True,exist_ok=True)
    case=json.loads((HERE.parent/"diagrams/cases.json").read_text())["Shannon_communication_system"]
    source=root/"Shannon_communication_system.svg"
    if not source.exists():
        name=source.name
        prefix=hashlib.md5(name.encode(),usedforsecurity=False).hexdigest()
        url=f"https://upload.wikimedia.org/wikipedia/commons/{prefix[0]}/{prefix[:2]}/{name}"
        with urlopen(Request(url,headers={"User-Agent":"BlindsightScopedBenchmark/0.10 (https://github.com/sathvikc/blindsight)"}),timeout=45) as response:
            content=response.read(1_000_000)
        assert hashlib.sha256(content).hexdigest()==case["svg"]
        source.write_bytes(content)
    assert hashlib.sha256(source.read_bytes()).hexdigest()==case["svg"]
    png=source.with_suffix(".png")
    subprocess.run(["inkscape",str(source),"-w","960","-b","white","-y","1","-o",str(png)],check=True)
    original=Image.open(png).convert("RGB")
    assert hashlib.sha256(original.tobytes()).hexdigest()==case["rgb"]
    result={}
    for count in (0,1,2):
        if count:
            w,h=original.size
            margin=70
            im=Image.new("RGB",(w+2*margin,h+2*margin),"white")
            im.paste(original,(margin,margin))
            d=ImageDraw.Draw(im)
            for inset in [10,35][:count]:
                d.rectangle((inset,inset,im.width-inset-1,im.height-inset-1),outline="black",width=3)
            path=root/f"enclosed-{count}.png"
            im.save(path)
        else:
            path=png
        if mode=="baseline" or not count:
            d=extract(str(path),modules=["diagram","containment"])
            graph=d.get("diagram").data
            output={"nodes":graph["nodes"],"links":graph["links"]}
        else:
            d=extract(str(path),modules=["scoped_diagram"])
            data=d.get("scoped_diagram").data
            frames=data["containment"]["frames"]
            scope=next((s for s in data["scopes"] if s["frame"]==count-1),None)
            output={"nodes":scope["graph"]["nodes"] if scope else [],"links":scope["graph"]["links"] if scope else [],
                    "route":d.scoped_diagram_path(count-1,0,3) if scope else None,
                    "frame_ancestry": [f["parent"] for f in frames[:count]]}
        if mode=="candidate" and count:
            # The original was not rescaled. Mapping from the original
            # normalized coordinates to the padded canvas must be exact.
            ow,oh=original.size
            def transform(x,y):
                return [(70+x*ow)/(ow+140),(70+y*oh)/(oh+140)]
            old=result[0]
            assert len(output["nodes"])==len(old["nodes"])==6
            assert len(output["links"])==len(old["links"])==5
            for before,after in zip(old["nodes"],output["nodes"]):
                l,t,r,b=before["box"]
                assert before["id"]==after["id"] and after["box"]==transform(l,t)+transform(r,b)
            for before,after in zip(old["links"],output["links"]):
                assert before["ends"]==after["ends"] and before["heads"]==after["heads"]
                assert after["path"]==[transform(x,y) for x,y in before["path"]]
            assert output["route"]=={"frames":list(range(count)),"links":[0,1,2,3]}
        result[count]={"rgb_sha256":hashlib.sha256(Image.open(path).convert("RGB").tobytes()).hexdigest(),**output}
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    run(Path(sys.argv[1]),sys.argv[2])
