"""Frozen scorer. Run from a source checkout using the prepared fixture directory."""
from __future__ import annotations
import argparse,json,hashlib,time
from pathlib import Path
import cv2,numpy as np
from blindsight.context import load_context

HERE=Path(__file__).resolve().parent
cv2.setNumThreads(1)

def baseline(ctx):
    """Simple public-pattern largest convex Canny contour, not pre-existing Blindsight API."""
    g=ctx.gray; h,w=g.shape
    if min(h,w)<32:return None
    edges=cv2.Canny(cv2.GaussianBlur(g,(5,5),0),30,90)
    edges=cv2.morphologyEx(edges,cv2.MORPH_CLOSE,np.ones((5,5),np.uint8))
    contours,_=cv2.findContours(edges,cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE)
    for c in sorted(contours,key=cv2.contourArea,reverse=True)[:40]:
        if not .06*w*h<=cv2.contourArea(c)<=.88*w*h:continue
        p=cv2.approxPolyDP(c,.02*cv2.arcLength(c,True),True).reshape(-1,2)
        if len(p)==4 and cv2.isContourConvex(p):
            return (p/np.array([w-1,h-1])).tolist()
    return None

def score(found,truth,w,h):
    if found is None:return dict(result="abstain")
    if truth is None:return dict(result="false_accept")
    a=np.array(found,dtype=np.float32)*np.array([w-1,h-1],np.float32)
    b=np.array(truth,dtype=np.float32)*np.array([w-1,h-1],np.float32)
    hull_a=cv2.convexHull(a);hull_b=cv2.convexHull(b)
    aa=cv2.contourArea(hull_a);bb=cv2.contourArea(hull_b)
    x,_=cv2.intersectConvexConvex(hull_a,hull_b)
    iou=x/(aa+bb-x)
    err=min(float(np.max(np.linalg.norm(a-np.roll(other,i,axis=0),axis=1))) for other in (b,b[::-1]) for i in range(4))
    frac=err/float(np.hypot(w-1,h-1))
    return dict(result="correct" if iou>=.90 and frac<=.025 else "wrong",iou=round(iou,6),max_corner_px=round(err,4),diagonal_fraction=round(frac,6))

def main():
    ap=argparse.ArgumentParser();ap.add_argument("fixtures",type=Path);ap.add_argument("split",choices=["dev","confirm"]);ap.add_argument("--candidate",action="store_true");args=ap.parse_args()
    rows=json.loads((HERE/"manifest.json").read_text())
    if args.candidate:from blindsight.modules.page_outline import run
    out=[]
    for r in rows:
        if r["split"]!=args.split:continue
        f=args.fixtures/r["file"];assert hashlib.sha256(f.read_bytes()).hexdigest()==r["sha256"]
        ctx=load_context(str(f))
        t=time.perf_counter();b=baseline(ctx);bt=(time.perf_counter()-t)*1000
        row=dict(id=r["id"],kind=r["kind"],source=r["source"],baseline=b,baseline_score=score(b,r["quad"],r["width"],r["height"]),baseline_ms=round(bt,3))
        if args.candidate:
            t=time.perf_counter();c=run(ctx);ct=(time.perf_counter()-t)*1000
            row.update(candidate=c,candidate_score=score(c.get("quad"),r["quad"],r["width"],r["height"]),candidate_ms=round(ct,3))
        ctx.pil.close();out.append(row)
    print(json.dumps(out,indent=2)+"\n",end="")
if __name__=="__main__":main()
