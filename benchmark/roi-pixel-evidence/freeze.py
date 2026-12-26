"""Freeze source bytes, controlled interventions and literal ROI truth before fitting."""
from __future__ import annotations
from hashlib import sha256
import json
from pathlib import Path
import sys

import cv2
import numpy as np
from PIL import Image, ImageOps
HERE=Path(__file__).resolve().parent
RAW,OUT=map(Path,sys.argv[1:3])
OUT.mkdir(parents=True,exist_ok=True)
cv2.setNumThreads(1)
def digest(p):return sha256(p.read_bytes()).hexdigest()
def save(path,a,**kw):
    path=OUT/path
    Image.fromarray(a).save(path,**kw)
    return path
def edges(M):
    E=M.copy(); E[:,2]+=.5-M[:,:2]@np.array([.5,.5]);return E
def centers(E,shape,box):
    y,x=np.ogrid[:shape[0],:shape[1]]
    X=E[0,0]*(x+.5)+E[0,1]*(y+.5)+E[0,2]
    Y=E[1,0]*(x+.5)+E[1,1]*(y+.5)+E[1,2]
    l,t,r,b=box
    return (X>=l)&(X<r)&(Y>=t)&(Y<b)
def matrix(w,h,qw,qh,angle=0,scale=1):
    M=cv2.getRotationMatrix2D(((qw-1)/2,(qh-1)/2),angle,scale)
    if angle==0 and scale==1:
        M[:,2]=[(w-qw)//2,(h-qh)//2]
    else:M[:,2]+=[(w-qw)/2,(h-qh)/2]
    return M
def patch(a,x,y,half):
    b=a.copy()
    area=np.s_[y-half:y+half,x-half:x+half]
    # Oppose the local median brightness; no fixed color assumption.
    fill=0 if float(a[area].mean())>127 else 255
    b[area]=fill
    return b,[x-half,y-half,x+half,y+half]
sources=json.loads((HERE/"sources.json").read_text())
pairs=[]; assets={}
def pair(source,kind,query,master,E,rois,patch_box=None,notes=""):
    with Image.open(query) as q: qw,qh=q.size
    with Image.open(master) as r: rw,rh=r.size
    if E is not None:
        footprint=cv2.transform(np.array([[[0,0],[qw,0],[qw,qh],[0,qh]]],np.float64),E)[0].astype(np.float32)
    rows=[]
    for name,box,expected in rois:
        l,t,r,b=box
        assert 0<=l<r<=rw and 0<=t<b<=rh
        if E is None:frac=None;count=None;actual=None
        else:
            region=np.array([[l,t],[r,t],[r,b],[l,b]],np.float32)
            area,_=cv2.intersectConvexConvex(region,footprint)
            frac=float(np.clip(area/((r-l)*(b-t)),0,1))
            mask=centers(E,(qh,qw),box);count=int(mask.sum())
            if patch_box:
                x,y,X,Y=patch_box;actual=int(mask[y:Y,x:X].sum())
            else:actual=0
            if expected=="partial":assert 0<frac<.9999
            if expected=="outside":assert frac==0
            if expected in ("edited","benign","outside_edit","tiny_edit","shadow","low_quality","too_small"):
                assert frac>.99999
            if expected=="outside_edit":assert actual==0
            if expected in ("edited","tiny_edit","shadow"):assert actual>0
        rows.append(dict(name=name,box=box,expected=expected,literal_coverage=frac,literal_query_center_count=count,literal_edit_center_count=actual))
    pairs.append(dict(id=f"pair-{len(pairs):02}",source=source,kind=kind,query=query.name,reference=master.name,
                      query_sha256=digest(query),reference_sha256=digest(master),query_size=[qw,qh],
                      reference_size=[rw,rh],literal_edge_matrix=E.tolist() if E is not None else None,
                      intervention_query_box=patch_box,rois=rows,notes=notes))
for i,s in enumerate(sources):
    k=s["id"];raw=RAW/(k+".src");assert digest(raw)==s["sha256"]
    with Image.open(raw) as im:
        assert list(im.size)==s["encoded_size"] and getattr(im,"n_frames",1)==1
        visual=ImageOps.exif_transpose(im).convert("RGBA")
        visual=Image.alpha_composite(Image.new("RGBA",visual.size,"white"),visual).convert("RGB")
        visual.thumbnail((1000,1000),Image.Resampling.LANCZOS)
        a=np.asarray(visual).copy()
    h,w=a.shape[:2];qw,qh=round(w*.58),round(h*.56);assert min(qw,qh)>150
    base=save(f"r{i:02}.png",a);assets[k]=(a,base)
    l,t=w//2-48,h//2-48;box=[l,t,l+96,t+96]
    exact=matrix(w,h,qw,qh); E=edges(exact)
    x0,y0=map(int,E[:,2]); q=a[y0:y0+qh,x0:x0+qw].copy()
    center=(qw//2,qh//2)
    b=save(f"q{i:02}-0.png",q)
    pair(k,"exact_crop",b,base,E,[("interior",box,"benign"),
      ("partial",[x0-24,y0+20,x0+24,y0+82],"partial"),
      ("outside",[4,4,40,40],"outside"),
      ("tiny_roi",[w//2,h//2,w//2+3,h//2+3],"too_small")])
    edited,extent=patch(q,*center,6)
    pair(k,"opaque_12x12",save(f"q{i:02}-1.png",edited),base,E,[("interior",box,"edited")],extent)
    edited,extent=patch(q,*center,2)
    pair(k,"tiny_4x4",save(f"q{i:02}-2.png",edited),base,E,[("interior",box,"tiny_edit")],extent)
    rotated=matrix(w,h,qw,qh,17 if i%2==0 else -17,.95)
    R=edges(rotated)
    rq=cv2.warpAffine(a,rotated,(qw,qh),flags=cv2.INTER_LINEAR|cv2.WARP_INVERSE_MAP)
    footprint=cv2.transform(np.array([[[0,0],[qw,0],[qw,qh],[0,qh]]],np.float64),R)[0]
    assert np.min(footprint)>=0 and footprint[:,0].max()<=w and footprint[:,1].max()<=h
    pair(k,"rotated_jpeg80",save(f"q{i:02}-3.jpg",rq,quality=80),base,R,[("interior",box,"benign")])
    edited,extent=patch(rq,*center,6)
    pair(k,"rotated_opaque_jpeg80",save(f"q{i:02}-4.jpg",edited,quality=80),base,R,[("interior",box,"edited")],extent)
    # Put a known patch in a corner of the inverse ROI's enclosing AABB,
    # entirely beyond the transformed required rectangle.
    mask=centers(R,rq.shape[:2],box)
    yy,xx=np.where(mask)
    dist=cv2.distanceTransform((~mask).astype(np.uint8),cv2.DIST_L2,5)
    use=np.zeros_like(mask);use[yy.min()+5:yy.max()-4,xx.min()+5:xx.max()-4]=True
    idx=np.argmax(np.where(use,dist,-1));y,x=np.unravel_index(idx,mask.shape)
    assert dist[y,x]>=8
    edited,extent=patch(rq,int(x),int(y),4)
    pair(k,"rotated_outside_roi_edit",save(f"q{i:02}-5.png",edited),base,R,[("interior",box,"outside_edit")],extent)
    rescaled=matrix(w,h,qw,qh,0,.77); S=edges(rescaled)
    rs=cv2.warpAffine(a,rescaled,(qw,qh),flags=cv2.INTER_LINEAR|cv2.WARP_INVERSE_MAP)
    pair(k,"resampled",save(f"q{i:02}-6.jpg",rs,quality=88),base,S,[("interior",box,"benign")])
    shadow=rq.copy();cx,cy=center;extent=[cx-20,cy-20,cx+20,cy+20]
    region=np.s_[cy-20:cy+20,cx-20:cx+20]
    yy,xx=np.ogrid[-20:20,-20:20]
    falloff=(1-(np.maximum(np.abs(yy+.5),np.abs(xx+.5))/20)**2)*.23
    shadow[region]=np.rint(shadow[region].astype(float)*(1-falloff[:,:,None])).astype(np.uint8)
    pair(k,"photometric_shadow",save(f"q{i:02}-7.png",shadow),base,R,[("interior",box,"shadow")],extent,
         "Controlled local dimming; actual appearance difference, cause not inferred. Challenge not a semantic-edit label.")
    pair(k,"rotated_jpeg30",save(f"q{i:02}-8.jpg",rq,quality=30),base,R,[("interior",box,"low_quality")],
         notes="Severe compression without intentional content edit; actual decoded pixels may differ.")
# Negative controls: no supported expected geometric mapping.
a,r=assets["p1"];h,w=a.shape[:2];q=np.asarray(Image.open(OUT/"q00-0.png").convert("RGB"))
b=[w//2-48,h//2-48,w//2+48,h//2+48]
pair("p1","reflect",save("n00.png",q[:,::-1].copy()),r,None,[("interior",b,"unsupported")])
pair("p1","unrelated",OUT/"q01-0.png",r,None,[("interior",b,"unsupported")])
pair("p1","blank",save("n02.png",np.full_like(q,255)),r,None,[("interior",b,"unsupported")])
qh,qw=q.shape[:2];dup=np.full((qh+50,2*qw+100,3),230,np.uint8)
dup[25:25+qh,25:25+qw]=q;dup[25:25+qh,qw+75:2*qw+75]=q
dupref=save("duplicate-ref.png",dup)
pair("p1","duplicate",OUT/"q00-0.png",dupref,None,[("interior",[35,35,95,95],"unsupported")])
# Animated source is not a still master/query contract even when frame zero looks valid.
gif=OUT/"n04.gif";second=q.copy();second[qh//2-8:qh//2+8,qw//2-8:qw//2+8]=0
Image.fromarray(q).save(gif,save_all=True,append_images=[Image.fromarray(second)],duration=100,loop=0)
pair("p1","animated",gif,r,None,[("interior",b,"unsupported")])
manifest={"source_manifest_sha256":digest(HERE/"sources.json"),"freeze_script_sha256":digest(Path(__file__)),
          "pairs":pairs}
p=HERE/"manifest.json"
content=json.dumps(manifest,indent=2)+"\n"
if p.exists():assert p.read_text()==content,"freeze divergence"
else:p.write_text(content)
print(len(pairs),"pairs",sum(len(x["rois"]) for x in pairs),"ROIs",digest(p))
