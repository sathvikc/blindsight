"""Frozen decoded-pixel canvas hypotheses versus independent existing baselines."""
from hashlib import sha256
import json,sys,time,statistics
from pathlib import Path
import cv2
import numpy as np
from PIL import Image
from blindsight import extract
from blindsight.context import load_context
from blindsight.modules.colors import _dominant_colors,_accent_colors

HERE=Path(__file__).resolve().parent
root,out=map(Path,sys.argv[1:3])
frozen=json.loads((HERE/"freeze.json").read_text())
sha=lambda b:sha256(b).hexdigest()
cv2.setNumThreads(1)

def edges(a):
    return (a[0,:],a[-1,:],a[:,0],a[:,-1])

def outer_components(eligible):
    _,labels=cv2.connectedComponents(eligible.astype(np.uint8),connectivity=4)
    selected=np.unique(np.concatenate([x.ravel() for x in edges(labels)]))
    return np.isin(labels,selected[selected!=0])

def matches(rgb,color,tol):
    return np.max(np.abs(rgb.astype(np.int16)-np.asarray(color,dtype=np.int16)),axis=2)<=tol

def candidate(rgb):
    border=np.concatenate(edges(rgb),axis=0)
    color=np.rint(np.median(border.astype(np.int16),axis=0)).astype(int)
    eligible=matches(rgb,color,8)
    rates=[float(x.mean()) for x in edges(eligible)]
    corner=bool(eligible[0,0] and eligible[0,-1] and eligible[-1,0] and eligible[-1,-1])
    info={"color":color.tolist(),"edge_support":rates}
    if min(rates)<.98 or not corner:return None,info|{"reason":"nonuniform-border"}
    mask=outer_components(eligible)
    if not .2 <= mask.mean() <= .998:return None,info|{"reason":"outside-area-gate"}
    return mask,info

def flood(rgb,color,tol):
    # Independent OpenCV mask-only flood-fill seeded from padded outside;
    # the fixed eligible predicate prevents chaining along gradients.
    eligible=matches(rgb,color,tol)
    padded=np.pad(eligible.astype(np.uint8),1,constant_values=1)
    cv2.floodFill(padded,None,(0,0),2,loDiff=0,upDiff=0,flags=4)
    return padded[1:-1,1:-1]==2

def truth_outer(a):
    # Use independent reference hash established by the pre-measure BFS.
    eligible=a==0
    p=np.pad(eligible.astype(np.uint8),1,constant_values=1)
    cv2.floodFill(p,None,(0,0),2,flags=4)
    return p[1:-1,1:-1]==2

def metrics(mask,truth,a):
    if mask is None:return {"status":"abstain"}
    tp=int(np.count_nonzero(mask&truth));fp=int(np.count_nonzero(mask&~truth));fn=int(np.count_nonzero(~mask&truth))
    core=a>=250;n=int(core.sum());lost=int(np.count_nonzero(mask&core))
    return {"status":"measured","removed_pixels":int(mask.sum()),"removed_fraction":float(mask.mean()),
            "outer_true_positive":tp,"outer_false_positive":fp,"outer_false_negative":fn,
            "precision":tp/(tp+fp) if tp+fp else None,"recall":tp/(tp+fn) if tp+fn else None,
            "f1":2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None,
            "core_removed":lost,"core_retention":1-lost/n if n else None,
            "all_alpha_zero_removed":int(np.count_nonzero(mask&(a==0)))}

def palette(rgb,remove):
    keep=rgb[~remove]
    if not len(keep):return []
    # At most 40k deterministic uniformly spaced indices within retained raster.
    if len(keep)>40000:
        keep=keep[np.linspace(0,len(keep)-1,40000,dtype=np.int64)]
    q=Image.fromarray(keep.reshape(1,-1,3)).quantize(colors=8,method=Image.MEDIANCUT)
    p=q.getpalette();counts=np.bincount(np.asarray(q).ravel(),minlength=8);n=counts.sum()
    bins=[(tuple(p[i*3:i*3+3]),float(c/n)) for i,c in enumerate(counts) if c]
    dom=_dominant_colors(bins)
    return dom+_accent_colors(bins,dom)

def target_recall(swatches,targets):
    cols=[np.array([int(s["hex"][i:i+2],16) for i in (1,3,5)]) for s in swatches]
    hits=[any(np.max(np.abs(c-np.asarray(t["rgb"])))<=32 for c in cols) for t in targets]
    return {"hits":sum(hits),"targets":len(hits),"hit_flags":hits}

def existing(path):
    d=extract(str(path),modules=["colors","regions"])
    color=d.get("colors").data;reg=d.get("regions").data["regions"]
    dom=color["dominant"]+color["accent"]
    return dom,dom+[r for r in reg if not r["background"]]

rows=[]
for r in frozen["cases"]:
    f=root/r["file"];layer=root/r["layer_file"]
    assert sha(f.read_bytes())==r["input_sha256"] and sha(layer.read_bytes())==r["layer_sha256"]
    with Image.open(layer) as im:a=np.asarray(im.convert("RGBA"))[:,:,3]
    ctx=load_context(str(f),composite_alpha=True)
    rgb=np.asarray(ctx.visual_pil.convert("RGB"));ctx.pil.close()
    assert sha(rgb.tobytes())==r["raster_rgb_sha256"] and sha(a.tobytes())==r["alpha_sha256"],r["id"]
    truth=truth_outer(a)
    assert sha(truth.astype("uint8").tobytes())==r["outer_mask_sha256"]
    # All methods see only the decoded composite; explicit known/alpha baselines
    # are separately identified as oracle-aided rather than automatic inference.
    t=time.perf_counter();m,info=candidate(rgb);elapsed=(time.perf_counter()-t)*1000
    baselines={}
    color=info["color"]
    for name,mask in (("global-estimated-key",matches(rgb,color,8)),
                      ("flood-estimated-key",flood(rgb,color,8)),
                      ("known-alpha-zero",a==0),("known-outer-alpha",truth)):
        baselines[name]=metrics(mask,truth,a)|{"palette":palette(rgb,mask)}
    known=r["canvas_rgb"]
    if known is not None:
        for tol in (0,8):
            mask=flood(rgb,known,tol)
            baselines[f"flood-known-{tol}"]=metrics(mask,truth,a)|{"palette":palette(rgb,mask)}
    if m is not None:
        assert np.array_equal(m,flood(rgb,color,8)) # same fixed-color connectivity, independent implementation
    dom,combined=existing(f)
    # A pragmatic existing API baseline with a caller-known content envelope:
    # measure the bounding crop, preserving pixels, not a synthetic segmented raster.
    points=np.argwhere(a>0)
    crop=[]
    if len(points):
        y,x=points.min(axis=0);Y,X=points.max(axis=0)+1
        if Y-y>=4 and X-x>=4:
            cp=root/"scratch-crop.png";Image.fromarray(rgb[y:Y,x:X]).save(cp)
            _,crop=existing(cp)
    candidate_palette=palette(rgb,m) if m is not None else []
    row={"id":r["id"],"negative":r["negative"],"family":r["family"],"kind":r["kind"],
         "palette_targets":r["palette_targets"],"candidate":metrics(m,truth,a)|info|{"palette":candidate_palette,"mask_ms":elapsed},
         "current_colors":dom,"current_combined":combined,"known-envelope-existing":crop,"baselines":baselines}
    for name,sw in (("candidate",candidate_palette),("current_colors",dom),("current_combined",combined),
                    ("known-envelope-existing",crop),*((n,v["palette"]) for n,v in baselines.items())):
        row.setdefault("swatch_recall",{})[name]=target_recall(sw,r["palette_targets"])
    rows.append(row)
    print(r["id"],row["candidate"]["status"],row["swatch_recall"]["candidate"]["hits"],row["swatch_recall"]["current_combined"]["hits"],flush=True)
out.write_text(json.dumps({"freeze_sha256":sha((HERE/"freeze.json").read_bytes()),"versions":{"opencv":cv2.__version__,"pillow":Image.__version__,"numpy":np.__version__},"rows":rows},indent=2)+"\n")
