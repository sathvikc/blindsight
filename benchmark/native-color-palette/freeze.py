import hashlib,json,math,re
from pathlib import Path
from PIL import Image
import numpy as np

sources=json.loads(Path("sources.json").read_text());auth=json.loads(Path("authored.json").read_text())
plans=[]
def rgb(s):
    if (m:=re.fullmatch(r"rgb\((\d+), (\d+), (\d+)\)",s)):return "#"+"".join(f"{int(c):02x}" for c in m.groups())
    return None
def box(b,w,h):return [max(0,math.floor(b[0])),max(0,math.floor(b[1])),min(w,math.ceil(b[2])),min(h,math.ceil(b[3]))]
def add(id,source,bounds,targets,limit=16,kind="real",basis=""):
    plans.append({"id":id,"source":source,"box":bounds,"targets":sorted(set(t for t in targets if t)),
                  "limit":limit,"kind":kind,"basis":basis})
for name in ("bootstrap-solid","bootstrap-outline","pico-solid","pico-outline"):
    a=auth[name];w,h=a["width"],a["height"];all_targets=[]
    for r in a["records"]:
        targets=[rgb(r["foreground"])]
        if r["opacity"]=="1" and r["backgroundImage"]=="none":targets.append(rgb(r["background"]))
        if float(r["borderWidth"].replace("px",""))>0:targets.append(rgb(r["border"]))
        # Transparent outlines are displayed over known white local wrapper.
        if r["background"]=="rgba(0, 0, 0, 0)":targets.append("#ffffff")
        add(name+"-"+str(r["i"]),name,box(r["box"],w,h),targets,
            basis="Actual published button, literal computed opaque RGB color/background/border; crop outward to integer DOM bounds.")
        all_targets.extend(targets)
    b=[min(r["box"][i] for r in a["records"]) if i<2 else max(r["box"][i] for r in a["records"]) for i in range(4)]
    add(name+"-row",name,box(b,w,h),all_targets,basis="All authored buttons in actual example row, same computed color targets; caller crop encompasses entire group.")
a=auth["stacked"];colors=[rgb(r["fill"]) for r in a["records"] if str(r["id"]).startswith(("series1-","series2-"))]
add("stacked-plot","stacked",box(a["graphs"],a["width"],a["height"]),colors,
    basis="Actual authored series1/series2 fills and plot enclosure, no chart semantics.")
add("stacked-legend","stacked",box(a["legend"],a["width"],a["height"]),colors+["#ffffff","#000000"],
    basis="Source legend fill swatches and white legend panel/black text as literal candidate colors.")
a=auth["swatches"];targets=[rgb(r["fill"]) for r in a["records"]]
add("swatches-top32","swatches",[0,0,a["width"],a["height"]],targets,32,basis="All 24 equally sized source swatches + background; explicit cap accommodates 25 known possible colors.")
add("swatches-top16","swatches",[0,0,a["width"],a["height"]],targets,16,"cap_control",
    "Same actual swatches, explicit smaller list; deterministic partial ties not a semantic palette.")
for name in ("photo","dither"):
    im=Image.open("rasters/"+name+".png")
    add(name,name,[0,0,*im.size],[],kind="real_control",basis="Actual licensed photograph/dithered test. No declared semantic targets; exact sample distribution only.")
# Tied one-per-color values in reverse packed order. Rare colored pixel is not special.
a=np.array([[[255-i, i, (i*9)%256] for i in range(32)]],np.uint8)
Image.fromarray(a).save("rasters/ties.png")
add("ties16","ties",[0,0,32,1],[],16,"synthetic","32 exact equally frequent values, input reverse order, tie must use ascending packed RGB.")
add("ties32","ties",[0,0,32,1],[],32,"synthetic","All colors complete.")
a=np.full((16,16,3),[10,20,30],np.uint8);a[0,0]=[200,1,2];a[1,0]=[200,1,2];a[15,15]=[5,200,2]
Image.fromarray(a).save("rasters/rare.png")
add("rare-top1","rare",[0,0,16,16],[],1,"synthetic","Two omitted exact colors, three omitted pixels.")
add("one-pixel-crop","rare",[15,15,16,16],["#05c802"],16,"synthetic","1×1 native crop; baseline ordinary descriptor minimum 4×4 may refuse.")
a=np.array([[[0,0,0,0],[255,0,0,0],[255,0,0,128],[255,0,0,255],[255,255,255,255]]],np.uint8)
Image.fromarray(a).save("rasters/alpha.png")
add("alpha","alpha",[0,0,5,1],[],16,"synthetic","Transparent black and red both white; half-alpha red white-matted.")
g=Image.new("P",(5,1));g.putpalette([1,2,3,1,2,3,4,5,6]+[0]*759);g.putdata([0,0,1,2,2]);g.save("rasters/key.png",transparency=bytes([0,255,128]))
add("key","key",[0,0,5,1],[],16,"synthetic","Explicit palette alpha table, duplicate palette RGB entries with different alpha.")
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
r={str(p):{"sha256":sha(p),"size":list(Image.open(p).size),"mode":Image.open(p).mode} for p in sorted(Path("rasters").glob("*.png")) if p.name!="oversize.png"}
# separate unsupported controls, not included as measured histogram plans
Image.new("RGB",(4,4),"red").save("rasters/unsupported.tiff")
Image.new("RGB",(4,4),"red").save("rasters/animated.gif",save_all=True,append_images=[Image.new("RGB",(4,4),"blue")])
Image.new("RGB",(4097,1),"red").save("rasters/oversize.png")
unsupported={p:sha("rasters/"+p) for p in ("unsupported.tiff","animated.gif","oversize.png")}
for p in plans:
 w,h=r["rasters/"+p["source"]+".png"]["size"];x,y,X,Y=p["box"];assert 0<=x<X<=w and 0<=y<Y<=h
out={"sources":sources,"authored_sha256":sha("authored.json"),"rasters":r,"unsupported":unsupported,"plans":plans}
Path("freeze.json").write_text(json.dumps(out,indent=2)+"\n")
print(len(plans),"plans",sum(len(p["targets"]) for p in plans if p["kind"]=="real"),"primary declared target color instances")
