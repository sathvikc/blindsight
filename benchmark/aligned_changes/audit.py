"""Audit actual fixture hashes and each recorded smoothed-pixel witness."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

HERE=Path(__file__).resolve().parent


def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()


def working(path,size):
    with Image.open(path) as image:
        rgb=image.convert("RGB")
        if rgb.size!=tuple(size):
            rgb=rgb.resize(tuple(size),Image.LANCZOS)
        return np.asarray(rgb)


def score_at(a,b,x,y):
    center_a=a[y,x].astype(np.float32)
    center_b=b[y,x].astype(np.float32)
    # Evaluate both directional neighborhood minima directly, only at the
    # reported witness point. No candidate component or residual helper used.
    neighbors_a=a[y-1:y+2,x-1:x+2].astype(np.float32)
    neighbors_b=b[y-1:y+2,x-1:x+2].astype(np.float32)
    return float(max(np.abs(center_a-neighbors_b).mean(axis=2).min(),
                     np.abs(center_b-neighbors_a).mean(axis=2).min()))


def audit(root):
    manifest=json.loads((HERE/"manifest.json").read_text())
    for row in manifest["sources"]:
        assert sha(root/"inputs"/row["reference"])==row["raster_sha256"]
        if row.get("file"):
            assert sha(root/"sources"/row["file"])==row["sha256"]
    for case in manifest["cases"]:
        for key in ("query","reference"):
            assert sha(root/"inputs"/case[key])==case[key+"_sha256"]
    witnesses=0; mapped=0; unmatched=0
    for split in ("dev","confirm"):
        for row in json.loads((HERE/(split+".json")).read_text())["rows"]:
            result=row["candidate"];location=result["location"]
            if location["status"]=="mapped":
                if split=="confirm":
                    assert row["correct_location"],row["id"]
                mapped+=1
            if row["kind"]=="unmatched":
                assert result["status"]=="abstain"
                unmatched+=1
            if not result.get("regions"):continue
            w,h=location["query_working_size"];rw,rh=location["reference_working_size"]
            N=np.asarray(location["query_to_reference"])
            q=working(root/"inputs"/row["query"],(w,h))
            r=working(root/"inputs"/row["reference"],(rw,rh))
            A=np.diag([rw,rh])@N[:,:2]@np.diag([1/w,1/h])
            t=N[:,2]*[rw,rh]-.5+A@[.5,.5]
            aligned=cv2.warpAffine(r,np.column_stack((A,t)),(w,h),flags=cv2.INTER_LINEAR|cv2.WARP_INVERSE_MAP)
            a=cv2.GaussianBlur(q,(0,0),1.2)
            b=cv2.GaussianBlur(aligned,(0,0),1.2)
            for region in result["regions"]:
                x0,y0,x1,y1=region["query_bbox"]
                corners=np.array([[x0,y0],[x1,y0],[x1,y1],[x0,y1]])
                assert np.allclose(corners@N[:,:2].T+N[:,2],region["reference_quad"],atol=3e-8,rtol=0)
                u,v=region["witness"]["query"]
                x,y=round(u*w-.5),round(v*h-.5)
                assert 0<x<w-1 and 0<y<h-1 and x0<=u<=x1 and y0<=v<=y1
                assert a[y,x].tolist()==region["witness"]["query_smoothed_rgb"]
                assert b[y,x].tolist()==region["witness"]["aligned_reference_smoothed_rgb"]
                val=score_at(a,b,x,y)
                assert abs(val-region["witness"]["local_rgb_residual"])<1e-4
                assert abs(val-region["max_local_rgb_residual"])<1e-4 and val>=19
                assert region["sampled_pixels"]>=region["core_pixels"]>0
                witnesses+=1
    print(len(manifest["sources"]),"source rasters;",len(manifest["cases"]),"pair hashes;",mapped,
          "mapped locations;",unmatched,"unmatched controls;",witnesses,"independently checked witnesses")


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("root",type=Path);a=p.parse_args();audit(a.root)
