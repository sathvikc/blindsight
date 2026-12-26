"""Freeze image bytes and reference-region labels before evaluating any matcher."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys

import cv2
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
INPUTS = Path(sys.argv[1])
OUT = Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

old = json.loads((HERE.parent / "exact-placement-ambiguity/manifest.json").read_text())
sources = [entry for entry in old["sources"] if entry["id"] in ("yellowstone", "appalachian", "blue-marble-map")]
sources.extend([
    {"id":"loc-window", "family":"LOC", "page":"https://blogs.loc.gov/thesignal/2018/05/iiif-at-the-library-of-congress/", "item":"https://www.loc.gov/item/98688370/", "url":"https://tile.loc.gov/image-services/iiif/service:gmd:gmd370:g3701:g3701p:rr000950/15800,4700,2200,1450/1100,/0/default.jpg", "credit":"G.W. & C.B. Colton & Co., 1883 railroad map; Library of Congress Geography and Map Division. 1883 publication; no images redistributed. Item-level rights page could not be reopened in this run.", "source_sha256":"59956e16734e2e135250aefa64e494d89d2bff7571b96728e2491a93e4c6068b"},
    {"id":"loc-published-crop","family":"LOC","page":"https://blogs.loc.gov/thesignal/2018/05/iiif-at-the-library-of-congress/","url":"https://tile.loc.gov/image-services/iiif/service:gmd:gmd370:g3701:g3701p:rr000950/16374,5055,1342,732/532,/0/default.jpg","credit":"Same 1883 map, independently published crop in LOC article.","source_sha256":"8788c12aab1e125fd806596221ba5c798f6ad2cd4f126548cadd7eadc2db8b91"}])
rasters = {}
for src in sources:
    path = INPUTS / (src["id"] + ".jpg")
    assert sha(path) == src["source_sha256"], path
    with Image.open(path) as img:
        src["decoded_size"] = list(img.size)
        rasters[src["id"]] = np.asarray(img.convert("RGB")).copy()

def save(name, array, exif=False):
    path = OUT / name
    img = Image.fromarray(array)
    if exif:
        metadata = Image.Exif()
        metadata[274] = 6
        img.save(path, quality=95, exif=metadata)
    else:
        img.save(path)
    return path

def entry(q, r, family, transform, boxes, kind, operation="locate", notes=""):
    with Image.open(q) as img: qw, qh = img.size
    with Image.open(r) as img: rw, rh = img.size
    rows = []
    if transform is not None:
        # Ground truth uses the literal sampling geometry, not any detector result.
        poly = cv2.transform(np.array([[[0,0],[qw,0],[qw,qh],[0,qh]]],np.float64), transform)[0]
    for label, box in boxes:
        l,t,h,b = box
        assert 0 <= l < h <= rw and 0 <= t < b <= rh
        if transform is None:
            truth, fraction = "indeterminate", None
        else:
            rectangle = np.array([[l,t],[h,t],[h,b],[l,b]],np.float32)
            area, _ = cv2.intersectConvexConvex(rectangle,poly.astype(np.float32))
            fraction = max(0., min(1., area / ((h-l)*(b-t))))
            # float32 oracle tolerance predeclared; labels well away from edges except named contacts.
            truth = "outside" if fraction <= 1e-7 else "fully_retained" if fraction >= 1-1e-7 else "partial"
            if label == "edge_contact":
                assert fraction <= 1e-7
            else:
                assert label.split("_")[0] in ("full","partial","outside")
                assert truth == {"full":"fully_retained","partial":"partial","outside":"outside"}[label.split("_")[0]], (label, fraction)
        rows.append({"id":label,"reference_box_pixels":box,"truth":truth,"fraction":fraction})
    pairs.append({"id":f"pair-{len(pairs):02}","query":q.name,"reference":r.name,"query_hash":sha(q),"reference_hash":sha(r),
        "query_size":[qw,qh],"reference_size":[rw,rh],"family":family,"kind":kind,"operation":operation,"notes":notes,
        "literal_query_to_reference_pixel_edges":transform.tolist() if transform is not None else None,"regions":rows})

pairs=[]
# Independently published crop and bounded comparison window; no new image rendering.
for key, name in [("loc-window","r00.jpg"),("loc-published-crop","q00.jpg")]:
    (OUT/name).write_bytes((INPUTS/(key+".jpg")).read_bytes())
entry(OUT/"q00.jpg",OUT/"r00.jpg","LOC",np.array([[671/532,0,287],[0,366/290,177.5]],np.float64),
    [("full_interior",[400,250,550,360]),("partial_right",[900,350,1000,450]),("outside_left",[25,150,125,250]),("edge_contact",[958,350,1000,450])],"published","locate","IIIF native bounds as published in LOC blog; decoded dimensions verified, exact independent box labels 1, .58, 0, 0.")

recipes=[
    ("yellowstone","USGS",[410,310],11,1.10,[300,155]),
    ("appalachian","USGS",[260,380],0,.95,[410,170]),
    ("blue-marble-map","NASA",[420,290],-9,1.05,[300,205]),
]
for no, (source,family,size,angle,scale,origin) in enumerate(recipes,1):
    src=rasters[source]
    mat=cv2.getRotationMatrix2D((0,0),angle,scale)
    mat[:,2]=origin
    q=cv2.warpAffine(src,mat,tuple(size),flags=cv2.INTER_LINEAR|cv2.WARP_INVERSE_MAP)
    edge=mat.copy(); edge[:,2] += .5 - mat[:,:2] @ np.array([.5,.5])
    qcorners=cv2.transform(np.array([[[0,0],[size[0],0],[size[0],size[1]],[0,size[1]]]],np.float64),edge)[0]
    center=qcorners.mean(axis=0)
    mx,my=map(int,center)
    # Use the midpoint of the derivative's right edge, and a wide master box
    # around it, independently of any feature fit.
    ex,ey=map(int,(qcorners[1]+qcorners[2])/2)
    boxes=[("full_interior",[mx-35,my-30,mx+35,my+30]),
           ("partial_crossing",[ex-60,ey-48,ex+60,ey+48]),
           ("outside_corner",[5,5,65,65])]
    r=save(f"r{no:02}.png",src)
    qq=save(f"q{no:02}.png",q)
    entry(qq,r,family,edge,boxes,"controlled")
    if no==1:
        edit=q.copy()
        edit[size[1]//2-18:size[1]//2+18,size[0]//2-22:size[0]//2+22]=[220,24,75]
        entry(save("q04.png",edit),r,family,edge,boxes,"edited","compare","Geometry known, opaque edit at center. Pixel agreement inside required region is not inferred.");
        entry(save("q05.jpg",q,exif=True),r,family,edge,boxes,"tagged","locate","EXIF6 is not applied in native pairwise coordinates.")
        entry(save("q06.png",q[:,::-1].copy()),r,family,None,[("reflection_unsupported",boxes[0][1])],"unsupported","locate","Reflection is not a supported orientation-preserving similarity.")
        base=q.copy()
        duplicate=np.full((650,940,3),255,np.uint8)
        duplicate[10:10+size[1],20:20+size[0]]=base
        duplicate[325:325+size[1],510:510+size[0]]=base
        entry(qq,save("r04.png",duplicate),family,None,[("ambiguous",[45,45,95,95])],"ambiguous","locate","Two witnessed exact translation placements.")
entry(OUT/"q01.png",OUT/"r02.png","USGS",None,[("unrelated",[450,230,520,280])],"unrelated","locate","Independent waterfall photographs.")
entry(OUT/"q00.jpg",OUT/"r01.png","LOC/USGS",None,[("unrelated",[450,230,520,280])],"unrelated","locate")
entry(save("q07.png",np.full((240,320,3),127,np.uint8)),OUT/"r03.png","NASA",None,[("blank",[450,230,520,280])],"blank","locate")
manifest={"sources":sources,"generation":{"opencv":cv2.__version__,"interpolation":"INTER_LINEAR | WARP_INVERSE_MAP; known edge coordinates distinct from pixel center sampling","truth":"OpenCV intersection of literal transform and reference ROI, not an independently estimated registration. Edge-touch exact zero. Freeze before matching."},"pairs":pairs}
(HERE/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
print(len(pairs),"pairs",sum(len(x["regions"]) for x in pairs),"regions")
