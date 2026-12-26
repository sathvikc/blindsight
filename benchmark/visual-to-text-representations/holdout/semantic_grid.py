"""Research-only named color topology grid, deterministic and pixel-derived."""
from __future__ import annotations

import cv2
import numpy as np
from PIL import Image

from blindsight.colornames import _PALETTE
from represent import Art, grid_size

MAX_CELLS = 420
MAX_COLORS = 12
MAX_BYTES = 920
MAX_COMPONENTS = 4
MIN_COMPONENT_CELLS = 4
ITERATIONS = 12
# Fixed mnemonic color codes; if two fitted centers share a named anchor,
# the further center uses an unused numeral. Each legend still carries RGB.
CODES = dict(zip((name for name, _ in _PALETTE),
                 "KxXLWRrMO DYVIGgECcSBbPmpANnT".replace(" ","")))
if len(set(CODES.values())) != len(_PALETTE) or len(CODES) != len(_PALETTE):
    raise ValueError("bad fixed color code table")


def lab(rgb):
    arr=np.asarray(rgb,dtype=np.float32)/255
    return cv2.cvtColor(arr.reshape(-1,1,3),cv2.COLOR_RGB2LAB).reshape(arr.shape)


def quantize(sample: Image.Image):
    """Median-cut seed, deterministic Lloyd iterations in CIE Lab coordinates."""
    rgb=np.asarray(sample)
    seed=sample.quantize(colors=MAX_COLORS,method=Image.Quantize.MEDIANCUT,
                         kmeans=2,dither=Image.Dither.NONE)
    seed_palette=seed.getpalette()
    centers_rgb=np.array([seed_palette[3*int(i):3*int(i)+3] for i in np.unique(seed)],np.uint8)
    centers=lab(centers_rgb)
    samples=lab(rgb).reshape(-1,3)
    for _ in range(ITERATIONS):
        labels=np.argmin(((samples[:,None]-centers[None,:])**2).sum(axis=2),axis=1)
        updated=np.stack([samples[labels==i].mean(axis=0) if np.any(labels==i) else c
                          for i,c in enumerate(centers)])
        if np.array_equal(updated,centers):break
        centers=updated
    palette=np.rint(cv2.cvtColor(centers.reshape(-1,1,3),cv2.COLOR_LAB2RGB).reshape(-1,3)*255).clip(0,255).astype(np.uint8)
    # Reassign to the actual rounded emitted RGB palette, removing duplicates.
    palette=np.unique(palette,axis=0)
    converted=lab(palette)
    labels=np.argmin(((samples[:,None]-converted[None,:])**2).sum(axis=2),axis=1)
    labels=labels.reshape(rgb.shape[:2])
    active=np.unique(labels)
    palette=palette[active]
    labels=np.searchsorted(active,labels)
    return labels,palette


def encode(image: Image.Image) -> tuple[Art, dict, np.ndarray]:
    w,h=grid_size(image.size,MAX_CELLS,1)
    sample=image.resize((w,h),Image.Resampling.BOX)
    grid,palette=quantize(sample)
    anchors=lab(np.array([rgb for _,rgb in _PALETTE],np.uint8))
    centers=lab(palette)
    distances=((centers[:,None]-anchors[None,:])**2).sum(axis=2)
    names=[_PALETTE[int(i)][0] for i in distances.argmin(axis=1)]
    # Assign canonical symbols to the closest cluster for each name, then
    # deterministic fallbacks to other clusters with that name.
    order=sorted(range(len(palette)),key=lambda i:(float(distances[i].min()),tuple(int(v) for v in palette[i])))
    symbol={}
    fallback=iter("0123456789qz")
    for i in order:
        code=CODES[names[i]]
        symbol[i]=code if code not in symbol.values() else next(fallback)
    rows=tuple("".join(symbol[int(c)] for c in row) for row in grid)
    legend=" ".join(f"{symbol[i]}={names[i].replace(' ','-')}/#{r:02x}{g:02x}{b:02x}"
                    for i,(r,g,b) in enumerate(palette.tolist()))
    header=f"Named color grid {w}x{h}; square cells. {legend}"
    components=[]
    for i in range(len(palette)):
        _,_,stats,_=cv2.connectedComponentsWithStats((grid==i).astype(np.uint8),connectivity=4)
        for x,y,width,height,area in stats[1:]:
            if area>=MIN_COMPONENT_CELLS:
                components.append((int(area),i,int(x),int(y),int(x+width),int(y+height)))
    # Largest connected same-palette patches are explicit geometry, not
    # object segmentation; dominant background is retained rather than guessed.
    components.sort(key=lambda c:(-c[0],c[1],c[3],c[2],c[5],c[4]))
    items=[]
    prefix="Largest connected patches (code,zero-based cell edges x0,y0,x1,y1; cells): "
    for area,i,x,y,X,Y in components[:MAX_COMPONENTS]:
        entry=f"{symbol[i]}:{x},{y},{X},{Y};{area}"
        candidate=header+"\n"+prefix+" ".join(items+[entry])
        if len(Art(candidate,rows).text().encode("ascii"))>MAX_BYTES:break
        items.append(entry)
    if items:header+="\n"+prefix+" ".join(items)
    art=Art(header,rows)
    if len(art.text().encode("ascii"))>MAX_BYTES:raise ValueError("payload exceeds fixed ceiling")
    reconstructed=palette[grid]
    info={"grid_size":[w,h],"colors":len(palette),"components_emitted":len(items),
          "rgb_mae_vs_area_samples":float(np.abs(reconstructed.astype(np.int16)-np.asarray(sample)).mean()),
          "lab_delta_e76_vs_area_samples":float(np.linalg.norm(lab(reconstructed)-lab(np.asarray(sample)),axis=2).mean())}
    return art,info,reconstructed
