"""Evaluate the single chosen prototype on the old pilot only, before holdout."""
from __future__ import annotations
from pathlib import Path
import json
from statistics import median
import cv2
import numpy as np
from PIL import Image
from represent import grid_size,palette_grid
from semantic_grid import encode,lab

PILOT=Path(__file__).resolve().parents[1]

def baseline(image,size):
    sample=image.resize(size,Image.Resampling.BOX)
    return np.asarray(sample.quantize(colors=12,method=Image.Quantize.MEDIANCUT,kmeans=2,
                                     dither=Image.Dither.NONE).convert("RGB"))

def metrics(image,recon):
    sample=np.asarray(image.resize((recon.shape[1],recon.shape[0]),Image.Resampling.BOX))
    x,y=lab(sample),lab(recon)
    def edges(a):
        return np.concatenate([(np.linalg.norm(a[:,1:]-a[:,:-1],axis=2)>=15).ravel(),
                               (np.linalg.norm(a[1:]-a[:-1],axis=2)>=15).ravel()])
    true=edges(x);pred=edges(y);tp=int((true&pred).sum())
    return {"rgb_mae":float(np.abs(recon.astype(np.int16)-sample).mean()),
            "mean_delta_e76":float(np.linalg.norm(x-y,axis=2).mean()),
            "strong_neighbor_edge_f1":None if int(true.sum()+pred.sum())==0 else 2*tp/int(true.sum()+pred.sum())}
def main():
    cv2.setNumThreads(1); cv2.ocl.setUseOpenCL(False)
    records={}
    for path in sorted((PILOT/"inputs").glob("*.png")):
        image=Image.open(path)
        art,info,recon=encode(image)
        old,_=palette_grid(image)
        same=baseline(image,tuple(info["grid_size"]))
        actual=baseline(image,grid_size(image.size,475,1))
        records[path.stem]={"new":metrics(image,recon)|{"bytes":len(art.text().encode("ascii"))},
          "same_size_median_cut":metrics(image,same),
          "original_palette":metrics(image,actual)|{"bytes":len(old.text().encode("ascii"))}}
    core=[v for k,v in records.items() if k not in ("r15","r16")]
    print(json.dumps({"cases":records,"primary_medians":{label:{metric:median(v[label][metric] for v in core if v[label][metric] is not None)
       for metric in core[0][label]} for label in core[0]}},indent=2))
if __name__=="__main__":main()
