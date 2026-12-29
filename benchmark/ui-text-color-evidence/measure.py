"""Current installed exact/palette color evidence versus frozen DOM/render oracle."""
import collections,hashlib,json,re
from pathlib import Path
import numpy as np
from PIL import Image
from blindsight import extract,measure_color_regions

m=json.load(open("freeze.json"))
assert hashlib.sha256(Path("freeze.json").read_bytes()).hexdigest()=="ae00b400ebc8992273849c25a26cfbab470e2af7b02e1547e5562c99fcc4f499"
assert hashlib.sha256(Path("protocol.md").read_bytes()).hexdigest()=="bd00a94eca2f9932f9eb46e905ddbcc5c0b6fcb8fe51193537551af75de39468"
W,H=m["viewport"]

def color(s):
    vals=re.findall(r"[\d.]+",s)
    assert s.startswith(("rgb(","rgba(")) and len(vals) in (3,4),s
    return tuple(map(int,vals[:3])),float(vals[3]) if len(vals)==4 else 1.

def hx(rgb):
    return "#%02x%02x%02x"%tuple(rgb)

def ratio(a,b):
    def L(c):
        x=np.array(c)/255;linear=np.where(x<=.04045,x/12.92,((x+.055)/1.055)**2.4)
        return float(linear@[.2126,.7152,.0722])
    x,y=sorted([L(a),L(b)])
    return (y+.05)/(x+.05)

def most(rgb,n=2):
    count=collections.Counter(map(tuple,rgb.reshape(-1,3)))
    return [{"hex":hx(c),"pixels":k} for c,k in count.most_common(n)]

def oracle_count(p,c):
    return int(np.all(p==c,axis=2).sum())

def measure(t):
    f=t["id"]+".png";g=t["id"]+"-hidden.png"
    assert hashlib.sha256(Path(f).read_bytes()).hexdigest()==t["visible_sha"]
    assert hashlib.sha256(Path(g).read_bytes()).hexdigest()==t["hidden_sha"]
    box=t["box"];x0,y0,x1,y1=box;coords=[x0/W,y0/H,x1/W,y1/H]
    with Image.open(f) as img:
        visible=np.array(img.convert("RGB").crop(box))
    with Image.open(g) as img:
        hidden=np.array(img.convert("RGB").crop(box))
    changed=np.any(visible!=hidden,axis=2)
    fg,alpha=color(t["chain"][0]["color"])
    reasons=[]
    if t["text"] is None:reasons.append("canvas_no_DOM_text")
    if alpha!=1:reasons.append("nonopaque_text")
    if any(float(s["opacity"])!=1 or s["mixBlendMode"]!="normal" or s["filter"]!="none" for s in t["chain"]):reasons.append("opacity_blend_or_filter")
    if t["chain"][0]["textShadow"]!="none":reasons.append("text_shadow")
    bg=None
    for s in t["chain"]:
        if s["backgroundImage"]!="none":
            reasons.append("background_image");break
        rgb,a=color(s["backgroundColor"])
        if a==1:
            bg=rgb;break
        if a!=0:
            reasons.append("background_alpha_layer");break
    if bg is None and not any(r in reasons for r in ("background_image","background_alpha_layer")):
        bg=(255,255,255)
    changed_count=int(changed.sum())
    changed_fg=int((changed & np.all(visible==fg,axis=2)).sum())
    bg_dist=most(hidden[changed].reshape(1,-1,3),4) if changed_count else []
    hidden_unique=len(np.unique(hidden[changed].reshape(-1,3),axis=0)) if changed_count else 0
    if not changed_count:reasons.append("no_text_paint_change")
    if bg is None or not changed_count or not np.all(hidden[changed]==bg):reasons.append("underlying_background_not_declared_flat")
    if not changed_fg:reasons.append("no_exact_foreground_witness")
    if bg is not None and not oracle_count(visible,bg):reasons.append("no_exact_background_witness")
    q={}
    for c in [fg]+([bg] if bg is not None and bg!=fg else []):
        rgb=hx(c);result=measure_color_regions(f,rgb,crop=coords)
        assert result["region"]["box_pixels"]==box and result["matched_pixels"]==oracle_count(visible,c)
        q[rgb]=dict(status=result["status"],matched_pixels=result["matched_pixels"],oracle_pixels=oracle_count(visible,c),hidden_rgb_pixels=oracle_count(hidden,c),coordinate_frame=result["coordinate_frame"],actual_box=box)
    # Hidden text image is a negative text-paint control on the eligible pair.
    if not reasons:
        neg=measure_color_regions(g,hx(fg),crop=coords)
        assert neg["matched_pixels"]==oracle_count(hidden,fg)
        assert neg["matched_pixels"]==0
    d=extract(f,modules=["stats","colors","indexed_color"],crop=coords).to_json()
    modules=d["modules"];pal=modules["colors"]["data"];idx=modules["indexed_color"]["data"]
    top=most(visible)
    colset={p["hex"] for p in pal["dominant"]+pal["accent"]};idxset={p["hex"] for p in idx["palette"]}
    pair={hx(fg),hx(bg)} if bg is not None else set()
    eligible=not reasons
    return dict(id=t["id"],family=t["family"],text=t["text"],box=box,foreground=hx(fg),declared_background=hx(bg) if bg is not None else None,
        changed_pixels=changed_count,exact_foreground_in_changed_mask=changed_fg,hidden_changed_unique_colors=hidden_unique,hidden_changed_top=bg_dist,
        eligible=eligible,abstention_reasons=reasons,declared_pair_ratio=ratio(fg,bg) if eligible else None,
        exact_color_queries=q,top2=top,top2_exact_pair=(set(p["hex"] for p in top)==pair) if eligible else None,
        approximate_palette=sorted(colset),palette_contains_pair=pair<=colset if eligible else None,
        indexed_palette=sorted(idxset),indexed_contains_pair=pair<=idxset if eligible else None,
        stats_contrast=modules["stats"]["data"]["contrast"],independent_count_equal=True)

rows=[]
for t in m["targets"]:
    a=measure(t);rows.append(a)
    print(a["id"],a["eligible"],a["abstention_reasons"],a["exact_foreground_in_changed_mask"],a["declared_pair_ratio"],a["top2_exact_pair"],a["palette_contains_pair"],a["indexed_contains_pair"],flush=True)
Path("results.json").write_text(json.dumps(rows,indent=2)+"\n")
