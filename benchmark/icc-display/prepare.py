"""Create source-preserving controlled ICC fixtures and freeze sample coordinates."""
from __future__ import annotations
from pathlib import Path
import json,hashlib,struct,zlib,sys
from PIL import Image,ImageDraw,PngImagePlugin
import numpy as np

root=Path(sys.argv[1]);out=Path(sys.argv[2]);out.mkdir(parents=True,exist_ok=True)
source=json.loads(Path(__file__).with_name("sources.json").read_text())
sha=lambda b:hashlib.sha256(b).hexdigest()
records=[]
profiles={}
for row in source["sources"]:
    f=root/row["file"];assert sha(f.read_bytes())==row["sha256"]
    with Image.open(f) as im:
        p=im.info.get("icc_profile")
        if p:
            assert sha(p)==row["icc_sha256"]
            profiles[row["id"]]=p
    if row["case"] in {"rgb-matrix","gray","cmyk"}:
        kind=row["case"]
    else:
        kind="refuse" if row["case"]!="literal-reference" else "literal-reference"
    records.append({"id":row["id"],"kind":kind,"directory":"source","file":row["file"],
                    "sha256":row["sha256"],"size":row["size"],"format":row["format"],
                    "mode":row["mode"],"orientation":row["orientation"],"source_family":row["family"],
                    "source_case":row["case"]})
p3=profiles["p3-rose"];gray=profiles["concert"];cmyk=profiles["twelve-cmyk-multichunk"]
srgb=(root/source["profile_reference"]["file"]).read_bytes()
assert sha(srgb)==source["profile_reference"]["sha256"]
def record(id,f,kind,mode=None,size=None,extra=None):
    r={"id":id,"directory":"control","file":f.name,"sha256":sha(f.read_bytes()),"kind":kind,
       "mode":mode,"size":list(size) if size else None,"format":f.suffix[1:].upper(),"orientation":None}
    if extra:r.update(extra)
    records.append(r)
def save(id,im,profile,kind="rgb-matrix",extension="png",extra=None,**kw):
    f=out/(id+"."+extension)
    if profile is not None:kw["icc_profile"]=profile
    im.save(f,**kw);record(id,f,kind,im.mode,im.size,extra);return f
colors=[(0,0,0),(255,255,255),(128,128,128),(32,32,32),(240,30,25),(25,220,90),
        (30,75,240),(247,150,20),(120,35,210),(0,255,0),(255,0,0),(0,0,255),
        (220,100,50),(57,170,120),(200,200,10),(35,130,180),(90,100,110),(230,15,190),
        (60,30,10),(235,230,220),(16,50,90),(90,205,210),(100,100,200),(250,200,185)]
rgb=Image.new("RGB",(192,128));d=ImageDraw.Draw(rgb)
centers=[]
for i,c in enumerate(colors):
    x=(i%6)*32;y=(i//6)*32;d.rectangle((x,y,x+31,y+31),fill=c)
    centers.append({"xy":[x+16,y+16],"p3_rgb":list(c),"alpha":255})
p3f=save("control-p3-opaque",rgb,p3,extra={"css_p3_centers":centers})
save("control-srgb-tagged",rgb,srgb)
save("control-rgb-key",rgb,p3,kind="alpha",extra={"known_transparency_key":[220,100,50]},transparency=(220,100,50))
a_values=[0,64,128,192,255]
rgba=Image.new("RGBA",(160,384));d=ImageDraw.Draw(rgba);apatches=[]
for i,c in enumerate(colors):
    for j,a in enumerate(a_values):
        x=j*32;y=i*16;d.rectangle((x,y,x+31,y+15),fill=(*c,a));apatches.append({"xy":[x+16,y+8],"p3_rgb":list(c),"alpha":a})
save("control-p3-alpha",rgba,p3,kind="alpha",extra={"css_p3_centers":apatches})
save("control-srgb-alpha",rgba,srgb,kind="alpha")
pal=Image.new("P",rgb.size);pal.putpalette([x for c in colors for x in c]+[0]*(768-3*len(colors)));dp=ImageDraw.Draw(pal)
for i,c in enumerate(colors):x=(i%6)*32;y=(i//6)*32;dp.rectangle((x,y,x+31,y+31),fill=i)
save("control-p3-palette",pal,p3,kind="alpha",bits=8,transparency=bytes(a_values[i%5] for i in range(len(colors))))
la=Image.new("LA",(160,112));d=ImageDraw.Draw(la)
gs=[0,16,32,64,128,220,255]
for i,g in enumerate(gs):
 for j,a in enumerate(a_values):x=j*32;y=i*16;d.rectangle((x,y,x+31,y+15),fill=(g,a))
save("control-gray-alpha",la,gray,kind="alpha")
g=la.getchannel("L");save("control-gray-key",g,gray,kind="alpha",transparency=128)
# CMYK sample colors, actual JPEG decode supplies samples, not nominal values.
ci=Image.new("CMYK",(160,96));d=ImageDraw.Draw(ci)
inks=[(0,0,0,0),(0,255,255,0),(255,0,255,0),(255,255,0,0),(0,0,0,255),
      (30,100,180,0),(200,40,30,15),(200,170,0,30),(10,80,90,80),(90,80,70,100),
      (128,128,128,0),(0,0,100,0),(20,0,80,0),(255,210,150,10),(100,50,0,180)]
for i,c in enumerate(inks):x=(i%5)*32;y=(i//5)*32;d.rectangle((x,y,x+31,y+31),fill=c)
save("control-cmyk",ci,cmyk,kind="cmyk",extension="jpg",quality=100,subsampling=0)
exif=Image.Exif();exif[274]=6
save("control-p3-exif6",rgb,p3,kind="orientation",extension="jpg",quality=98,subsampling=0,exif=exif,extra={"orientation":6})
# Actual unsupported modes and malformed metadata. None is used as a positive.
save("refuse-untagged-rgb",rgb,None,kind="refuse")
s=PngImagePlugin.PngInfo();s.add(b"sRGB",b"\x00")
save("refuse-srgb-chunk-only",rgb,None,kind="refuse",pnginfo=s)
save("refuse-mismatched-gray-on-rgb",rgb,gray,kind="refuse")
save("refuse-mismatched-cmyk-on-rgb",rgb,cmyk,kind="refuse")
save("refuse-mismatched-rgb-on-gray",g,p3,kind="refuse")
save("refuse-cmyk-untagged",ci,None,kind="refuse",extension="jpg",quality=95)
save("refuse-16bit-gray",Image.new("I;16",(32,24),32000),gray,kind="refuse")
save("refuse-apng",rgba,p3,kind="refuse",save_all=True,append_images=[rgba.transpose(Image.Transpose.FLIP_LEFT_RIGHT)],duration=[60,60],loop=0)
# Add malformed profile/header variants with valid PNG pixel payload.
def mutate_profile(id,func):
    b=bytearray(p3);func(b);save(id,rgb,bytes(b),kind="refuse")
mutate_profile("refuse-icc-size",lambda b:b.__setitem__(slice(0,4),struct.pack(">I",len(b)+16)))
mutate_profile("refuse-icc-signature",lambda b:b.__setitem__(slice(36,40),b"xxxx"))
mutate_profile("refuse-icc-version",lambda b:b.__setitem__(8,5))
mutate_profile("refuse-icc-device-link",lambda b:b.__setitem__(slice(12,16),b"link"))
mutate_profile("refuse-icc-invalid-tag-offset",lambda b:b.__setitem__(slice(136,140),struct.pack(">I",len(b)+20)))
mutate_profile("refuse-icc-duplicate-tag",lambda b:b.__setitem__(slice(144,148),b[132:136]))
mutate_profile("refuse-icc-tag-count",lambda b:b.__setitem__(slice(128,132),struct.pack(">I",65535)))
# PNG chunk surgery, with unchanged compressed raster and valid CRCs.
def chunk(name,data):return struct.pack(">I",len(data))+name+data+struct.pack(">I",zlib.crc32(name+data)&0xffffffff)
def chunks(data):
    pos=8;out=[]
    while pos<len(data):
        n=struct.unpack_from(">I",data,pos)[0]; name=data[pos+4:pos+8];payload=data[pos+8:pos+8+n];out.append((name,payload));pos+=12+n
    return out
def png_variant(id,parts):
    f=out/(id+".png");f.write_bytes(b"\x89PNG\r\n\x1a\n"+b"".join(chunk(n,d) for n,d in parts));record(id,f,"refuse")
parts=chunks(p3f.read_bytes());iccp=next(x for x in parts if x[0]==b"iCCP")
pos=next(i for i,x in enumerate(parts) if x[0]==b"iCCP")
png_variant("refuse-duplicate-iccp",parts[:pos]+[iccp]+parts[pos:])
png_variant("refuse-conflicting-srgb",parts[:pos]+[(b"sRGB",b"\x00")]+parts[pos:])
png_variant("refuse-conflicting-cicp",parts[:pos]+[(b"cICP",bytes([1,13,0,1]))]+parts[pos:])
png_variant("refuse-late-iccp",[x for x in parts if x[0]!=b"iCCP"][:-1]+[iccp,parts[-1]])
png_variant("refuse-iccp-truncated",parts[:pos]+[(b"iCCP",b"ICC\x00\x00"+zlib.compress(p3)[:-4])]+parts[pos+1:])
png_variant("refuse-iccp-trailing",parts[:pos]+[(b"iCCP",b"ICC\x00\x00"+zlib.compress(p3)+b"x")]+parts[pos+1:])
png_variant("refuse-iccp-oversize",parts[:pos]+[(b"iCCP",b"ICC\x00\x00"+zlib.compress(b"\0"*(1024*1024+1)))]+parts[pos+1:])
big=bytearray(parts[0][1]);struct.pack_into(">II",big,0,5000,4000)
png_variant("refuse-pixel-cap",[(b"IHDR",bytes(big))]+parts[1:])
f=out/"refuse-source-cap.png";f.write_bytes(p3f.read_bytes())
with f.open("ab") as fh:fh.truncate(32*1024*1024+1)
record("refuse-source-cap",f,"refuse")
# JPEG APP2 sequence surgery using the actual controlled multichunk JPEG.
j=(out/"control-cmyk.jpg").read_bytes()
def jpeg_parts(b):
    pos=2;head=[]
    while pos<len(b):
        if b[pos]!=255:raise ValueError("unexpected marker")
        mark=b[pos+1]
        if mark==0xDA:return head,b[pos:]
        n=struct.unpack_from(">H",b,pos+2)[0];head.append((mark,b[pos:pos+2+n]));pos+=2+n
    raise ValueError("no SOS")
h,tail=jpeg_parts(j);ids=[i for i,(m,d) in enumerate(h) if m==0xe2 and d[4:16]==b"ICC_PROFILE\0"]
assert len(ids)>1
def jpeg_variant(id,new):
 f=out/(id+".jpg");f.write_bytes(b"\xff\xd8"+b"".join(x[1] for x in new)+tail);record(id,f,"refuse")
i=ids[0];jpeg_variant("refuse-jpeg-icc-missing",h[:i]+h[i+1:])
jpeg_variant("refuse-jpeg-icc-duplicate",h[:i]+[h[i]]+h[i:])
bad=bytearray(h[i][1]);bad[16]=0;jpeg_variant("refuse-jpeg-icc-sequence-zero",h[:i]+[(0xe2,bytes(bad))]+h[i+1:])
bad=bytearray(h[i][1]);bad[17]=bad[17]+1;jpeg_variant("refuse-jpeg-icc-count-conflict",h[:i]+[(0xe2,bytes(bad))]+h[i+1:])
for row in records:
    if row["kind"] not in {"rgb-matrix","gray","cmyk","alpha","orientation","literal-reference"}:continue
    w,h=row["size"]; xs=sorted({min(w-1,(2*i+1)*w//64) for i in range(32)});ys=sorted({min(h-1,(2*i+1)*h//64) for i in range(32)})
    row["samples"]=[[x,y] for y in ys for x in xs]
    if "css_p3_centers" in row:
        # Independent analytic gamut eligibility from the standard P3 and
        # sRGB RGB-to-XYZ D65 matrices; used only to grade the CSS comparison.
        P=np.array([[.4865709486482162,.265667693169093,.1982172852343625],[.2289745640697488,.6917385218365064,.079286914093745],[0,.0451133818589026,1.043944368900976]])
        S=np.array([[.4123907992659595,.357584339383878,.1804807884018343],[.2126390058715104,.7151686787677559,.0721923153607337],[.0193308187155918,.1191947797946259,.9505321522496607]])
        for c in row["css_p3_centers"]:
            v=np.array(c["p3_rgb"])/255;lin=np.where(v<=.04045,v/12.92,((v+.055)/1.055)**2.4)
            slin=np.linalg.solve(S,P@lin);c["in_srgb_gamut"]=bool((slin>=-1e-6).all() and (slin<=1+1e-6).all())
manifest={"source_manifest_sha256":sha(Path(__file__).with_name("sources.json").read_bytes()),"cases":records}
f=Path(__file__).with_name("freeze.json")
f.write_text(json.dumps(manifest,separators=(",",":"),ensure_ascii=False)+"\n")
print(len(records),sha(f.read_bytes()))
