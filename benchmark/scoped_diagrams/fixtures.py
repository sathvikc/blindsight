"""Original nested-frame diagrams, with truth fixed by authored geometry."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys

from PIL import Image, ImageDraw, ImageOps


def build(root: Path):
    root.mkdir(parents=True, exist_ok=True)
    cases = {}
    # No OCR, semantic labels, or implicit path across a panel boundary.
    specs = [
        ("dev", "plain", 3, False, 1),
        ("complete", "arrow", 3, False, 1),
        ("reverse", "reverse", 3, False, 1),
        ("cut", "cut", 3, False, 1),
        ("branch", "branch", 3, False, 1),
        ("dot", "dot", 3, False, 1),
        ("thin", "arrow", 1, False, 1),
        ("wide", "arrow", 5, False, 1),
        ("dark", "arrow", 3, True, 1),
        ("nested", "arrow", 3, False, 2),
        ("nested_cut", "cut", 3, False, 2),
        ("frame_gap", "frame_gap", 3, False, 1),
        ("touch_boundary", "touch_boundary", 3, False, 1),
        ("scaled", "arrow", 4, False, 2),
    ]
    for name, kind, stroke, inverted, depth in specs:
        im = Image.new("L", (900, 480), 255)
        draw = ImageDraw.Draw(im)
        frames = [(20, 20, 879, 459)]
        if depth == 2:
            frames.append((50, 45, 849, 434))
        for f in frames:
            draw.rectangle(f, outline=0, width=3)
        nodes = [(105, 115, 255, 235), (365, 115, 515, 235), (625, 115, 775, 235)]
        for box in nodes:
            draw.rectangle(box, outline=0, width=stroke)
        for i, (a, b) in enumerate(zip(nodes, nodes[1:])):
            draw.line([(a[2], 175), (b[0], 175)], fill=0, width=stroke)
            if kind in ("arrow", "cut", "branch", "frame_gap", "touch_boundary"):
                draw.polygon([(b[0],175),(b[0]-18,166),(b[0]-18,184)],fill=0)
            elif kind == "reverse":
                draw.polygon([(a[2],175),(a[2]+18,166),(a[2]+18,184)],fill=0)
            elif kind == "dot" and i == 0:
                draw.ellipse((b[0]-21,166,b[0]-2,184),fill=0)
        if kind == "cut":
            draw.rectangle((300,160,313,190), fill=255)
        if kind == "branch":
            draw.line([(312,175),(312,85)],fill=0,width=stroke)
        if kind == "touch_boundary":
            draw.line([(312,175),(312,20)],fill=0,width=stroke)
        if kind == "frame_gap":
            draw.rectangle((20,60,28,90), fill=255)
        if inverted:
            im=ImageOps.invert(im)
        scale = 2 if name == "scaled" else 1
        if scale != 1:
            im=im.resize((im.width*scale,im.height*scale), Image.Resampling.NEAREST)
        path=root/(name+".png")
        im.save(path)
        w,h=900,480
        norm=lambda box:[box[0]/w,box[1]/h,(box[2]+1)/w,(box[3]+1)/h]
        # Each query specifies directedness and expected *supported* route as
        # the exact ordered node indices; None means no such visible route.
        if kind in ("arrow","frame_gap"):
            forward=[0,1,2]
            reverse=None
        elif kind=="reverse":
            forward=None
            reverse=[2,1,0]
        else:
            forward=reverse=None
        undirected=[0,1,2] if kind not in ("cut","branch","touch_boundary") else None
        cases[name]={"split":"dev" if name=="dev" else "confirm",
                     "size":list(im.size),"rgb_sha256":hashlib.sha256(im.convert("RGB").tobytes()).hexdigest(),
                     "frames":[norm(f) for f in frames], "nodes":[norm(b) for b in nodes],
                     "scope_expected":kind not in ("frame_gap","touch_boundary"),
                     "queries":[{"start":0,"end":2,"directed":True,"route":forward},
                                {"start":2,"end":0,"directed":True,"route":reverse},
                                {"start":0,"end":2,"directed":False,"route":undirected}]}
    return cases


if __name__=="__main__":
    print(json.dumps(build(Path(sys.argv[1])),indent=2))
