"""Prepare frozen independent alpha-layer truth and exact color witnesses."""
from collections import deque
from hashlib import sha256
from io import BytesIO
import json,sys
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
import cairosvg

raw,output,manifest=map(Path,sys.argv[1:4])
output.mkdir(parents=True,exist_ok=True)
sources=json.loads(manifest.read_text())["sources"]
HERE=Path(__file__).resolve().parent
sha=lambda b:sha256(b).hexdigest()
rows=[]

def connected_alpha_zero(a):
    # Independent literal four-neighbor traversal: only source alpha-zero.
    h,w=a.shape
    mask=np.zeros((h,w),bool)
    queue=deque()
    for y,x in [(0,x) for x in range(w)]+[(h-1,x) for x in range(w)]+[(y,0) for y in range(h)]+[(y,w-1) for y in range(h)]:
        if a[y,x]==0 and not mask[y,x]:
            mask[y,x]=True;queue.append((y,x))
    while queue:
        y,x=queue.popleft()
        for yy,xx in ((y-1,x),(y+1,x),(y,x-1),(y,x+1)):
            if 0<=yy<h and 0<=xx<w and not mask[yy,xx] and a[yy,xx]==0:
                mask[yy,xx]=True;queue.append((yy,xx))
    return mask

def targets(rgb,core):
    # Fixed independent histogram witnesses: actual decoded opaque core only.
    pixels=rgb[core]
    if not len(pixels):return []
    q=(pixels>>5).astype(np.int32)
    keys=q[:,0]*64+q[:,1]*8+q[:,2]
    count=np.bincount(keys,minlength=512)
    result=[]
    for k in sorted(range(512),key=lambda k:(-int(count[k]),k)):
        if count[k] < .08*len(pixels):break
        v=np.rint(pixels[keys==k].mean(axis=0)).astype(int)
        if any(np.max(np.abs(v-np.array(r["rgb"])))<=48 for r in result):continue
        result.append({"rgb":v.tolist(),"core_coverage":float(count[k]/len(pixels)),"core_pixels":int(count[k])})
        if len(result)==3:break
    return result

def freeze(id,source,kind,layer,canvas=None,transparent=False,negative=False):
    layer=layer.convert("RGBA")
    a=np.asarray(layer)[:,:,3]
    core=a>=250
    if canvas is None:
        visual=layer.convert("RGB")
    else:
        if isinstance(canvas,tuple):bg=Image.new("RGBA",layer.size,(*canvas,255))
        else:bg=canvas.convert("RGBA")
        visual=Image.alpha_composite(bg,layer).convert("RGB")
    if transparent:
        assert canvas==(255,255,255)
        inp=layer
    else:inp=visual
    rgb=np.asarray(visual)
    truth=connected_alpha_zero(a)
    out=output/(id+".png");inp.save(out)
    # PNG alpha layer is the original witnessed placement, not reconstructed from RGB.
    layer_path=output/(id+".layer.png");layer.save(layer_path)
    rows.append({"id":id,"source":source["id"],"family":source["family"],"kind":kind,
      "negative":negative,"transparent_input":transparent,"file":out.name,"layer_file":layer_path.name,
      "source_sha256":source.get("sha256"),"input_sha256":sha(out.read_bytes()),"layer_sha256":sha(layer_path.read_bytes()),
      "raster_rgb_sha256":sha(rgb.tobytes()),"outer_mask_sha256":sha(truth.astype("uint8").tobytes()),
      "alpha_sha256":sha(a.tobytes()),"width":layer.width,"height":layer.height,
      "canvas_rgb":list(canvas) if isinstance(canvas,tuple) else None,
      "outer_pixels":int(truth.sum()),"all_zero_alpha":int((a==0).sum()),"core_pixels":int(core.sum()),
      "palette_targets":targets(rgb,core)})

def original(s):
    f=raw/s["file"];b=f.read_bytes()
    assert sha(b)==s["sha256"]
    if f.suffix==".svg":
        # Independent real SVG rendering on transparent 512-square target.
        # CairoSVG's default preserveAspectRatio keeps authored viewBox shapes.
        b=cairosvg.svg2png(bytestring=b,output_width=512,output_height=512)
        with Image.open(BytesIO(b)) as im:return im.convert("RGBA")
    with Image.open(f) as im:return im.convert("RGBA")

for s in sources:
    im=original(s)
    if s["kind"]=="opaque-control":
        im.thumbnail((512,512),Image.Resampling.LANCZOS)
        assert np.asarray(im)[:,:,3].min()==255
        freeze(s["id"]+"-full",s,"full-frame-photo",im,negative=True)
        continue
    for variant,size,extent,color in (("sparse",512,96,(255,255,255)),
                                     ("dense",384,280,(36,44,58))):
        asset=im.copy();asset.thumbnail((extent,extent),Image.Resampling.LANCZOS)
        # Smaller native artwork remains small; never create extra resolved detail.
        layer=Image.new("RGBA",(size,size));layer.paste(asset,((size-asset.width)//2,(size-asset.height)//2))
        freeze(s["id"]+"-"+variant,s,"actual-solid-composite",layer,color)
    if s["id"] in ("tw-memo","photo-chicken"):
        asset=im.copy();asset.thumbnail((96,96),Image.Resampling.LANCZOS)
        layer=Image.new("RGBA",(512,512));layer.paste(asset,((512-asset.width)//2,(512-asset.height)//2))
        freeze(s["id"]+"-transparent",s,"actual-alpha-control",layer,(255,255,255),transparent=True)

control={"id":"literal-controls","family":"controlled","sha256":None}
def shape(id,fn,canvas=(255,255,255),negative=False,kind="literal-control"):
    layer=Image.new("RGBA",(160,160));d=ImageDraw.Draw(layer);fn(d)
    freeze(id,control,kind,layer,canvas,negative=negative)

# White object entirely enclosed by a dark outline.
shape("enclosed-white",lambda d:(d.rectangle((35,35,125,125),fill=(0,0,0,255)),d.rectangle((42,42,118,118),fill=(255,255,255,255))))
# Actual transparent hole inside a colored ring remains disconnected from outer canvas.
shape("transparent-hole",lambda d:(d.ellipse((30,30,130,130),fill=(40,160,60,255)),d.ellipse((45,45,115,115),fill=(0,0,0,0))))
# Visually indistinguishable actual content touching the white surrounding canvas.
shape("same-color-touch",lambda d:(d.rectangle((0,50,110,110),fill=(255,255,255,255)),d.rectangle((70,70,125,90),fill=(240,20,60,255))),negative=True)
shape("near-color-touch",lambda d:(d.rectangle((0,50,110,110),fill=(250,252,249,255)),d.rectangle((70,70,125,90),fill=(240,20,60,255))),negative=True)
shape("colored-edge-touch",lambda d:d.rectangle((0,40,95,100),fill=(10,80,190,255)))
shape("near-color-detached",lambda d:(d.rectangle((30,40,130,120),fill=(250,252,249,255)),d.ellipse((55,55,105,105),fill=(0,40,180,255))),negative=True)
# A frame is declared actual content on all pixels, not an inferred canvas.
shape("opaque-frame",lambda d:(d.rectangle((0,0,159,159),fill=(245,245,245,255)),d.rectangle((15,15,144,144),fill=(30,80,180,255))),negative=True)
shape("opaque-blank",lambda d:d.rectangle((0,0,159,159),fill=(245,245,245,255)),negative=True)
shape("blank-canvas",lambda d:None,negative=True)
# Real gradients/texture are not a fixed-color canvas.
layer=Image.new("RGBA",(160,160));ImageDraw.Draw(layer).rectangle((50,50,110,110),fill=(0,80,190,255))
for id,amp in (("gradient-strong",100),("gradient-near",6)):
    line=np.rint(np.linspace(250-amp,250,160)).astype("uint8")
    bg=np.repeat(np.tile(line,(160,1))[:,:,None],3,axis=2)
    freeze(id,control,"gradient-control",layer,Image.fromarray(bg),negative=(amp>8))
rng=np.random.default_rng(1617)
bg=rng.integers(100,240,(160,160,3),dtype="uint8")
freeze("texture",control,"texture-control",layer,Image.fromarray(bg),negative=True)

report={"sources":len(sources),"renderer":cairosvg.__version__,"pillow":Image.__version__,"cases":rows}
(HERE/"freeze.json").write_text(json.dumps(report,indent=2)+"\n")
print(len(rows),"cases",len(sources),"sources")
