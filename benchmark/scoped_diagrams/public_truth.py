"""Frozen manually inspected source-raster boxes and route questions.

Unsupported line styles remain abstention/miss controls, not synthetic successes.
"""
import hashlib
import json
from pathlib import Path
import sys
from PIL import Image

# Coordinates read visually from the 960px raster, before candidate code.
# Some drawings deliberately lack a strict rectangular scope, or use dashes.
CASES = {
    "Approvals.svg": ([(17,17,943,872)], [(227,106,358,168),(424,106,555,168),
        (424,339,555,401),(790,516,921,578)], True,
        [(0,1,True,[0,1]),(1,0,True,None),(2,3,True,[2,3])]),
    "UmlPd Diagram-1.svg": ([(15,15,945,401)], [(72,159,377,297),(584,159,889,297)], True,
        [(0,1,False,None),(0,1,True,None)]),
    "Reactor Pattern - UML 2 Component Diagram.svg": ([(116,1,806,319)],
        [(144,123,392,248),(529,77,778,292)], True, [(1,0,False,None)]),
    "High level object storage architecture.svg": ([(6,230,405,553)],
        [(44,285,365,360),(44,434,365,509)], True, [(0,1,False,None)]),
    # Rounded nested boundaries, non-scoped hierarchy or slanted package
    # edges do not establish a supported rectangular scope.
    "ABasicComputer.svg": ([(312,195,650,488)],[(389,254,571,346),(389,367,571,458)],
        False, []),
    "CPU block diagram.svg": ([],[],False,[]),
    "UML diagrams overview.svg": ([],[],False,[]),
    "UmlVerteilungsdiagramm.svg": ([],[],False,[]),
}


def build(root):
    result={}
    for name,(frames,nodes,scope,queries) in CASES.items():
        source=root/name
        im=Image.open(source.with_suffix(".png")).convert("RGB")
        w,h=im.size
        norm=lambda box:[box[0]/w,box[1]/h,box[2]/w,box[3]/h]
        result[name]={"split":"public","size":[w,h],
                      "source_sha256":hashlib.sha256(source.read_bytes()).hexdigest(),
                      "rgb_sha256":hashlib.sha256(im.tobytes()).hexdigest(),
                      "frames":[norm(x) for x in frames],"nodes":[norm(x) for x in nodes],
                      "scope_expected":scope,
                      "queries":[{"start":a,"end":b,"directed":d,"route":r} for a,b,d,r in queries]}
    return result


if __name__=="__main__":
    print(json.dumps(build(Path(sys.argv[1])),indent=2))
