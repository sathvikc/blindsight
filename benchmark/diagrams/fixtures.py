"""Build the original rasters and verify local Commons renders against the freeze."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

HERE = Path(__file__).resolve().parent
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


# Coordinates manually read on the white 960-wide renders. Indices start at 0.
PUBLIC = {
    "Simple_feedback_control_loop": ("dev", [(328,43,464,172), (594,45,729,174)], "0>1"),
    "Block_Diagram_for_Feedback": ("dev", [(363,294,527,458)], ""),
    "Shannon_communication_system": ("confirm", [
        (6,60,133,186), (196,60,322,186), (463,108,495,140),
        (638,60,764,186), (827,60,954,186), (417,249,543,376)],
        "0>1 1>2 2>3 3>4 5>2"),
    "C_compilation_steps": ("confirm", [
        (0,0,196,82), (344,0,539,82), (0,267,196,348),
        (344,267,539,348), (683,133,959,214)], "0>1 2>3"),
    "ABasicComputer": ("confirm", [
        (390,75,570,165), (390,255,570,345), (390,367,570,459),
        (39,375,159,465), (786,375,906,465), (390,547,570,638),
        (213,15,745,525), (312,195,650,487)],
        "3>2 2>4 5>2 1>2 2>1 2>5 5>0 0=4 3=0 5=0 2=0 1=0"),
    "Superheterodyne_receiver_block_diagram": ("confirm", [
        (237,248,312,323), (377,96,452,171), (648,97,723,173)], ""),
    "Clean_Architecture_+_DDD,_full_application": ("confirm", [
        (0,38,630,473), (654,38,959,358), (654,394,959,713), (364,382,601,446),
        (0,494,309,559), (321,493,630,559), (0,570,309,635),
        (321,570,630,635), (0,649,309,713), (321,648,630,713)], ""),
}


def build(root):
    cases = {}

    def record(name, split, group, boxes, links):
        path = root / (name + ".png")
        im = Image.open(path).convert("RGB")
        cases[name] = dict(split=split, group=group, boxes=boxes, links=links.split(),
                           size=im.size, rgb=hashlib.sha256(im.tobytes()).hexdigest())

    for name, (split, boxes, links) in PUBLIC.items():
        record(name, split, "public", boxes, links)
        cases[name]["svg"] = digest(root / (name + ".svg"))

    def draw(name, split, centers, routes, *, width=3, scale=1, invert=False,
             erase=None, extra=(), rounded=False, fill="white", marks=()):
        im = Image.new("RGB", (900, 560), "white")
        d = ImageDraw.Draw(im)
        font = ImageFont.truetype(FONT, 21)
        boxes = []
        ink = "#152638"
        for i, (x, y) in enumerate(centers):
            box = (x-60,y-30,x+60,y+30)
            boxes.append(box)
            d.rounded_rectangle(box, radius=9 if rounded else 0, fill=fill,
                                outline=ink, width=width)
            d.text((x,y), ["Fetch","Parse","Store","Send","Retry","Wait"][i],
                   font=font, fill=ink, anchor="mm")
        truth = []
        for link, *points in routes:
            if link:
                truth.append(link)
            d.line(points, ink, width, joint="curve")
            if link and link[1] in ">=":
                for (x,y), (a,b) in [(points[-1],points[-2]), (points[0],points[1])]:
                    dx, dy = (a>x)-(a<x), (b>y)-(b<y)
                    size = 10+2*width
                    d.polygon([(x,y)] + [(x+size*dx+s*dy, y+size*dy-s*dx)
                                        for s in (-size//2, size//2)], ink)
                    if link[1] != "=":
                        break
        for line in extra:
            d.line(line, ink, width)
        if erase:
            d.rectangle(erase, fill="white")
        for mark in marks:
            d.rectangle(mark, fill=ink)
        if invert:
            im = ImageOps.invert(im)
        if scale != 1:
            im = im.resize(tuple(round(s*scale) for s in im.size), Image.Resampling.LANCZOS)
            boxes = [[round(v*scale) for v in b] for b in boxes]
        im.save(root / (name+".png"))
        record(name, split, "drawn" if truth else "control", boxes, " ".join(truth))

    draw("switch", "dev", [(120,140),(460,140),(460,440),(750,440)],
         [("0>1",(180,140),(400,140)), ("2>1",(460,410),(460,170)),
          ("2-3",(520,440),(690,440))])
    draw("step", "dev", [(130,100),(650,395)],
         [("0>1",(190,100),(370,100),(370,395),(590,395))], width=2)
    draw("corner", "dev", [(180,400),(685,100)],
         [("0>1",(180,370),(180,100),(625,100))], invert=True, width=4)
    draw("break", "dev", [(210,300),(540,300)], [("",(270,300),(480,300))],
         erase=(390,280,415,320))
    draw("cross", "dev", [(100,225),(730,225),(370,90),(370,460)],
         [("",(160,225),(670,225)), ("",(370,120),(370,430))])
    draw("absent", "dev", [(120,280),(400,280),(690,280)], [])
    draw("cycle", "confirm", [(100,90),(740,90),(740,455),(100,455)],
         [("0>1",(160,90),(680,90)), ("1>2",(740,120),(740,425)),
          ("2>3",(680,455),(160,455)), ("3>0",(100,425),(100,120))],
         scale=1.45, rounded=True, fill="#e0edfc")
    draw("split", "confirm", [(110,260),(450,70),(750,400),(770,70)],
         [("0>1",(170,246),(260,246),(260,70),(390,70)),
          ("0>2",(170,274),(330,274),(330,400),(690,400)),
          ("1>3",(510,70),(710,70))], width=2, scale=0.73)
    draw("return", "confirm", [(220,130),(220,380),(710,260)],
         [("0>1",(160,130),(60,130),(60,380),(160,380)),
          ("2>0",(710,230),(710,130),(280,130)),
          ("1-2",(280,380),(710,380),(710,290))], width=5, invert=True)
    draw("bus", "confirm", [(105,155),(430,155),(760,155),(760,390),(430,390)],
         [("0=1",(165,155),(370,155)), ("2>1",(700,155),(490,155)),
          ("2-3",(760,185),(760,360)), ("4>3",(490,390),(700,390))], width=1)
    draw("detour", "confirm", [(140,225),(430,225),(750,225)],
         [("2>0",(750,255),(750,470),(140,470),(140,255))], scale=2.2)
    draw("hidden", "confirm", [(250,130),(250,445)], [("",(250,160),(250,415))],
         erase=(238,223,262,239), width=4)
    draw("partial", "confirm", [(90,310),(475,310),(760,310),(290,75),(290,430)],
         [("",(150,310),(415,310)), ("",(290,105),(290,400)),
          ("1>2",(535,310),(700,310))], width=2)
    draw("fork", "confirm", [(160,220),(765,220),(410,410)],
         [("",(220,220),(705,220)), ("",(410,220),(410,380))])
    draw("divider", "confirm", [(230,270),(665,270)],
         [("",(310,270),(585,270))], width=2)
    draw("stubs", "confirm", [(155,175),(670,175)],
         [("",(215,175),(610,175))], extra=[[(395,100),(395,310)]])
    draw("cards", "confirm", [(130,195),(340,195),(550,195),(760,195)],
         [], extra=[[(20,245),(855,245)]], rounded=True)
    draw("bars", "confirm", [], [], marks=[(x,500-h,x+80,500)
         for x,h in zip((150,310,470,630),(150,220,330,270))])
    draw("caps", "confirm", [(130,190),(580,190)], [("0-1",(190,190),(520,190))],
         marks=[(499,183,514,197)])
    # Independent renderer. Graphviz plain coordinates are bottom-up inches
    # with a 4pt margin outside the graph in the PNG.
    for name, split, direction, links in [
        ("run","dev","LR","0>1 1>2"),
        ("cascade","confirm","TB","0>1 1>2 2>3 3>4"),
        ("merge","confirm","LR","0>2 1>2 2>3 2>4"),
        ("tree","confirm","TB","0>1 0>2 1>3 1>4 2>5 2>6"),
    ]:
        source = ("digraph { rankdir="+direction+"; splines=ortho; ranksep=0.95;"
                  "node [shape=box width=1.2 height=0.55]; "
                  + "; ".join(e.replace(">", "->") for e in links.split()) + "}")
        plain = subprocess.check_output(["dot", "-Tplain"], input=source.encode()).decode()
        subprocess.run(["dot","-Tpng","-o",str(root/(name+".png"))],
                       input=source.encode(), check=True)
        height = float(plain.splitlines()[0].split()[3])
        bounds = {}
        for row in plain.splitlines():
            if row.startswith("node "):
                _, i, x, y, w, h, *_ = row.split()
                x,y,w,h = map(float,(x,y,w,h))
                bounds[int(i)] = [round(a*96+4*96/72) for a in
                                  (x-w/2,height-y-h/2,x+w/2,height-y+h/2)]
        record(name, split, "dot", [bounds[i] for i in sorted(bounds)], links)
    return cases


if __name__ == "__main__":
    result = json.dumps(build(Path(sys.argv[1])), indent=2) + "\n"
    if "--freeze" in sys.argv:
        (HERE / "cases.json").write_text(result)
    elif result != (HERE / "cases.json").read_text():
        raise SystemExit("Rasters differ from freeze. Check fonts and renderer versions.")

