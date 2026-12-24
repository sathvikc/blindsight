"""Verify archived quad edge support directly against fixture luma pixels."""
from __future__ import annotations
import argparse,json,hashlib
from pathlib import Path
import cv2,numpy as np
from blindsight.context import load_context

HERE=Path(__file__).resolve().parent

def main():
    ap=argparse.ArgumentParser();ap.add_argument("fixtures",type=Path);ap.add_argument("outputs",nargs="+",type=Path);args=ap.parse_args()
    records={r["id"]:r for r in json.loads((HERE/"manifest.json").read_text())}
    quads=edges=negatives=0
    for result_file in args.outputs:
        for r in json.loads(result_file.read_text()):
            d=r["candidate"];meta=records[r["id"]];f=args.fixtures/meta["file"]
            assert hashlib.sha256(f.read_bytes()).hexdigest()==meta["sha256"]
            if d["status"]!="located":
                assert "quad" not in d
                negatives+=1;continue
            ctx=load_context(str(f));g=ctx.gray
            w,h=d["working_size"]
            if (w,h)!=(g.shape[1],g.shape[0]):g=cv2.resize(g,(w,h),interpolation=cv2.INTER_AREA)
            q=np.rint(np.array(d["quad"],np.float64)*[w-1,h-1]).astype(np.float32)
            assert cv2.isContourConvex(q)
            delta=np.roll(q,-1,axis=0)-q;lengths=np.linalg.norm(delta,axis=1)
            center=q.mean(axis=0);step=float(np.clip(lengths.min()*.015,4,10))
            for j,e in enumerate(d["edge_support"]):
                a=q[j];b=q[(j+1)%4];direction=b-a
                normal=np.array([-direction[1],direction[0]])/np.linalg.norm(direction)
                if np.dot(normal,center-(a+b)*.5)<0:normal*=-1
                line=np.stack([a+direction*t for t in np.linspace(.08,.92,48)])
                values=[[],[]]
                for k in (.7,1.2,1.7):
                    for idx,sign in enumerate((1,-1)):
                        xy=np.rint(line+sign*normal*step*k).astype(int)
                        assert np.all(xy[:,0]>=0) and np.all(xy[:,0]<w) and np.all(xy[:,1]>=0) and np.all(xy[:,1]<h)
                        values[idx].append(g[xy[:,1],xy[:,0]].astype(float))
                contrast=np.median(values[0],axis=0)-np.median(values[1],axis=0)
                assert int((contrast>=12).sum())==e["brighter_inward"]
                assert round(float(np.median(contrast)),2)==e["median_luma_step"]
                assert e["samples"]==48
                edges+=1
            quads+=1;ctx.pil.close()
    print(json.dumps({"quads":quads,"edges":edges,"step_samples":48*edges,"abstentions":negatives}))
if __name__=="__main__":main()
