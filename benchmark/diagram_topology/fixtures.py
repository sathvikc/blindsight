"""Freeze topology cases before evaluating the candidate; no image metadata enters extraction."""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

HERE = Path(__file__).resolve().parent


def build(root):
    cases = {}

    def record(name, split, group, im, boxes, links, **extra):
        im = im.convert("RGB")
        im.save(root / (name + ".png"))
        cases[name] = dict(split=split, group=group, size=list(im.size), boxes=boxes,
                           links=links.split(), rgb=hashlib.sha256(im.tobytes()).hexdigest(), **extra)

    def draw(name, split, boxes, routes, truth, *, width=2, scale=1, shade=0,
             erase=(), extra=(), caps=(), invert=False):
        im = Image.new("L", (660, 460), 255)
        d = ImageDraw.Draw(im)
        for box in boxes:
            d.rectangle(box, outline=shade, width=width)
        for points, heads in routes:
            d.line(points, fill=shade, width=width)
            for tip, last in ([(points[-1], points[-2])] if heads == "end" else
                              [(points[0], points[1]), (points[-1], points[-2])] if heads == "both" else
                              [(points[0], points[1])] if heads == "start" else []):
                x,y=tip
                dx=(last[0]>x)-(last[0]<x)
                dy=(last[1]>y)-(last[1]<y)
                d.polygon([tip, (x+12*dx+6*dy,y+12*dy-6*dx),
                           (x+12*dx-6*dy,y+12*dy+6*dx)], fill=shade)
        for line in extra:
            d.line(line, fill=shade, width=width)
        for cap in caps:
            d.rectangle(cap, fill=shade)
        for cut in erase:
            d.rectangle(cut, fill=255)
        if invert:
            im = ImageOps.invert(im)
        if scale != 1:
            im = im.resize((round(im.width*scale),round(im.height*scale)),Image.Resampling.LANCZOS)
        boxes = [[round(v*scale) for v in b] for b in boxes]
        record(name,split,"pillow",im,boxes,truth)

    a=(30,80,160,180); b=(500,80,630,180)
    draw("dev_aligned", "dev", [a,b], [([(160,130),(500,130)],"end")], "0>1")
    draw("dev_gap", "dev", [a,b], [([(160,130),(500,130)],"end")], "",
         erase=[(330,120,330,140)])
    draw("dev_rect_cap", "dev", [a,b], [([(160,130),(500,130)],"")], "0-1",
         caps=[(484,122,490,138)])
    draw("dev_parallel_ambiguous", "dev", [a,b],
         [([(160,108),(500,108)],""), ([(160,152),(500,152)],"")], "",
         width=2)
    # The exact same raster has an equally valid shared-border-box interpretation.
    amb=cases["dev_parallel_ambiguous"]
    amb["group"]="ambiguity"
    amb["interpretations"]=[{"boxes":[a,b],"links":["0-1","0-1"]},
                            {"boxes":[a,b,(160,108,500,152)],"links":[]}]
    # True narrow parallel strokes have no qualifying rectangular hole.
    draw("near_parallel","confirm", [(55,40,195,150),(455,40,605,150)],
         [([(195,92),(455,92)],""), ([(195,101),(455,101)],"")], "0-1 0-1",width=1)
    draw("parallel_bend","confirm", [(40,60,155,160),(480,285,610,405)],
         [([(155,107),(300,107),(300,322),(480,322)],"end"),
          ([(155,137),(250,137),(250,369),(480,369)],"start")], "0>1 1>0",width=3)
    draw("internal_one_pixel_gap","confirm", [(42,64,165,164),(478,64,607,164)],
         [([(165,114),(478,114)],"end")],"",width=1,erase=[(321,111,321,117)])
    draw("endpoint_blank_four","confirm", [(42,50,165,152),(480,50,607,152)],
         [([(170,101),(480,101)],"end")],"",width=1)
    draw("crossing","confirm", [(20,175,120,280),(540,175,640,280),(280,15,380,110),(280,348,380,443)],
         [([(120,224),(540,224)],"end"), ([(330,110),(330,348)],"end")],"",width=1)
    draw("spur","confirm", [(30,70,170,165),(500,70,630,165)],
         [([(170,133),(500,133)],"end")],"",width=2,extra=[[(340,133),(340,186)]])
    draw("caption_contact","confirm", [(30,65,170,160),(495,65,630,160)],
         [([(170,130),(495,130)],"end")],"",width=2,extra=[[(330,130),(330,117),(345,117),(345,103),(330,103)]])
    draw("cap","confirm", [(70,180,200,280),(450,180,590,280)],
         [([(200,228),(450,228)],"")],"0-1",width=1,caps=[(439,222,446,235)])
    draw("nested","confirm", [(30,30,278,360),(64,72,210,160),(64,202,210,290)], [],"")
    draw("side_adjacent","confirm", [(60,100,220,230),(220,100,390,230),(445,100,625,230)], [],"")
    draw("thin_scaled","confirm", [(35,120,185,238),(465,120,625,238)],
         [([(185,183),(465,183)],"both")],"0=1",width=1,scale=1.57,shade=80)
    draw("inverted_return","confirm", [(45,44,177,149),(470,309,610,415)],
         [([(177,96),(351,96),(351,367),(470,367)],"start")],"1>0",
         width=3,invert=True,scale=0.84)
    draw("blank","confirm", [],[],"")
    # New independently rendered designs; truth uses source edges & plain coordinates.
    for name,split,direction,edges,dpi,penwidth in (
        ("dev_chain","dev","TB",[(0,1),(1,2),(2,3)],96,1),
        ("vertical_run","confirm","TB",[(0,1),(1,2),(2,3),(3,4),(4,5)],96,1),
        ("wide_run","confirm","LR",[(0,1),(1,2),(2,3),(3,4)],121,0.9),
        ("reverse_run","confirm","BT",[(0,1),(1,2),(2,3)],96,1),
        ("branching","confirm","LR",[(0,1),(0,2),(1,3),(2,4),(3,5),(4,5)],96,1),
    ):
        source=(f"digraph {{ rankdir={direction}; splines=ortho; ranksep=1.01; "
                f"graph [dpi={dpi}]; node [shape=box width=1.37 height=0.67 penwidth=1]; "
                f"edge [penwidth={penwidth}]; " + "; ".join(f"{a}->{b}" for a,b in edges) + "}")
        plain=subprocess.check_output(["dot","-Tplain"],input=source.encode()).decode()
        path=root / (name+".png")
        subprocess.run(["dot","-Tpng","-o",str(path)],input=source.encode(),check=True)
        height=float(plain.splitlines()[0].split()[3])
        bounds={}
        for line in plain.splitlines():
            if line.startswith("node "):
                _,i,x,y,w,h,*_=line.split(); x,y,w,h=map(float,(x,y,w,h))
                bounds[int(i)]=[round(v*dpi+4*dpi/72) for v in (x-w/2,height-y-h/2,x+w/2,height-y+h/2)]
        record(name,split,"graphviz",Image.open(path),[bounds[i] for i in sorted(bounds)],
               " ".join(f"{a}>{b}" for a,b in edges))
    # Public original CC0 render. Coordinates manually marked only on visible rectangles.
    path=root/"FlowChart.png"
    record("FlowChart","confirm","public",Image.open(path),
           [(10,1,398,98),(18,1112,398,1248),(10,1324,398,1422)],"1>2",
           source="https://commons.wikimedia.org/wiki/File:FlowChart.svg",
           sha1="17800c246800198b5bf063f5119c2da0f3844707")
    return cases


if __name__ == "__main__":
    root=Path(sys.argv[1])
    data=json.dumps(build(root),indent=2)+"\n"
    if "--freeze" in sys.argv:
        (HERE/"cases.json").write_text(data)
    elif data != (HERE/"cases.json").read_text():
        raise SystemExit("Rasters differ from freeze")
