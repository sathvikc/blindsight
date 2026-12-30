"""Larger explicit ROI only; native RGB8 evidence, caps, ownership and transports."""
from __future__ import annotations

import json
import struct
import zlib

import jsonschema
import numpy as np
import pytest
from PIL import Image, ImageFile, ImageCms, PngImagePlugin

from blindsight import (measure_color_regions, measure_color_regions_batch,
                        measure_color_palette, measure_color_runs, measure_color_connectivity,
                        mcp_server)
from blindsight import color_regions as native, color_palette as palette
from blindsight.cli import main
from blindsight.mcp_schemas import OUTPUT_SCHEMAS
from test_pixel_changes import _header_only_png


def crop(size, box):
    w,h=size;x,y,X,Y=box
    return [x/w,y/h,X/w,Y/h]


def save(tmp_path, im, name="image.png", **kwargs):
    p=tmp_path/name;im.save(p,**kwargs);return p


def strip_provenance(result):
    return {**{k:v for k,v in result.items() if k!="region"},
            "coordinate_frame":"decoded-image-pixel-edges"}


def test_native_color_large_exact_9m_and_roi_4m_fragmentation(tmp_path):
    size=(4000,2250);box=[0,0,2000,2000];box2=[2000,250,4000,2250]
    rgb=np.zeros((size[1],size[0],3),np.uint8);rgb[::2,::2]=255
    path=save(tmp_path,Image.fromarray(rgb));del rgb
    q=measure_color_regions(path,"#ffffff",crop=crop(size,box));jsonschema.validate(q,OUTPUT_SCHEMAS["measure_color_regions"])
    assert q["status"]=="component_cap" and q["matched_pixels"]==q["components"]==q["eligible_components"]==1_000_000
    assert q["matched_fraction"]==.25 and q["regions"]==[] and not q["regions_complete"]
    assert q["region"]=={"original_width":4000,"original_height":2250,"box_pixels":box}
    inv=measure_color_palette(path,crop=crop(size,box));jsonschema.validate(inv,OUTPUT_SCHEMAS["measure_color_palette"])
    assert inv["colors"]==[{"color":"#000000","pixels":3_000_000},{"color":"#ffffff","pixels":1_000_000}]
    assert inv["measured_pixels"]==4_000_000 and inv["colors_complete"] and inv["omitted_pixels"]==0
    b=measure_color_regions_batch(path,[{"color":"#ffffff","crop":crop(size,box)},{"color":"#000000","crop":crop(size,box2)}]);jsonschema.validate(b,OUTPUT_SCHEMAS["measure_color_regions_batch"])
    assert b["results"][0]==q and b["results"][1]["matched_pixels"]==3_000_000 and b["results"][1]["components"]==1
    assert b["results"][1]["regions"][0]=={"box_pixels":box,"bbox":[0,0,1,1],"pixels":3_000_000}
    assert b["results"][1]["region"]["box_pixels"]==box2


@pytest.mark.parametrize("fmt",["png","jpg"])
def test_explicit_large_native_roi_exact_direct_crop(tmp_path,fmt):
    size=(3840,2160);box=[2123,1102,2132,1111];im=Image.new("RGB",size,(45,67,123));im.paste((200,31,80),(2125,1104,2129,1108))
    opts={"exif":Image.Exif().tobytes()}
    if fmt=="jpg":
        exif=Image.Exif();exif[274]=6;opts["exif"]=exif.tobytes()
    else:
        opts["icc_profile"]=ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    path=save(tmp_path,im,"source."+fmt,**opts);del im
    with Image.open(path) as source:
        decoded=source.crop(box).convert("RGB");colors=["#%02x%02x%02x"%decoded.getpixel((0,0)),"#%02x%02x%02x"%decoded.getpixel((3,3)),"#010203"]
        exported=save(tmp_path,decoded,"derived.png")
    inv=measure_color_palette(path,crop=crop(size,box),limit=8);expected=measure_color_palette(exported,limit=8)
    assert strip_provenance(inv)==expected and inv["region"]["box_pixels"]==box and not inv["exif_applied"]
    calls=[{"color":v,"crop":crop(size,box),"tolerance":2 if i==1 else 0} for i,v in enumerate(colors)]
    direct=measure_color_regions_batch(exported,[{k:v for k,v in q.items() if k!="crop"} for q in calls])
    batch=measure_color_regions_batch(path,[*calls,calls[0]])
    assert [strip_provenance(r) for r in batch["results"]]==[*direct["results"],direct["results"][0]]
    assert batch["results"][0]==measure_color_regions(path,**calls[0])
    assert batch["results"][0] is not batch["results"][-1]
    assert batch["results"][2]["status"]=="no_match" and batch["results"][2]["matched_pixels"]==0
    assert measure_color_palette(path)["reason"]=="input_cap"
    assert measure_color_regions(path,colors[0])["reason"]=="input_cap"
    assert measure_color_runs(path,colors[0],axis="rows",positions=[1102],span=[2123,2132])["reason"]=="input_cap"
    assert measure_color_connectivity(path,colors[0],points=[[2123,1102]])["reason"]=="input_cap"


@pytest.mark.parametrize("kind",["rgba","la","rgb-key","gray-key","palette-index","palette-table","one-key"])
def test_large_roi_alpha_on_white_same_as_old_native_policy(tmp_path,kind):
    size=(2001,2000);box=[5,6,9,7];colors=["#ffffff","#ff0000","#010203","#ff7f7f"]
    opts={}
    if kind=="rgba":
        im=Image.new("RGBA",size,(10,20,30,255));pix=[(255,0,0,255),(255,0,0,128),(1,2,3,0),(0,0,0,255)];im.putpixel((0,0),(1,2,3,0));expected=[(255,0,0),(255,127,127),(255,255,255),(0,0,0)]
    elif kind=="la":
        im=Image.new("LA",size,(10,255));pix=[(255,255),(0,128),(1,0),(30,255)];im.putpixel((0,0),(34,0));expected=[(255,255,255),(127,127,127),(255,255,255),(30,30,30)]
    elif kind=="rgb-key":
        im=Image.new("RGB",size,(1,2,3));pix=[(1,2,3),(255,0,0),(10,20,30),(1,2,4)];opts={"transparency":(1,2,3)};expected=[(255,255,255),*pix[1:]]
    elif kind=="gray-key":
        im=Image.new("L",size,3);pix=[3,2,10,255];opts={"transparency":3};expected=[(255,255,255),(2,2,2),(10,10,10),(255,255,255)]
    elif kind in ("palette-index","palette-table"):
        im=Image.new("P",size,1);im.putpalette([1,2,3,255,0,0,10,20,30]+[0]*759);pix=[0,1,2,0]
        opts={"transparency":0 if kind=="palette-index" else bytes([0,255,128])}
        expected=[(255,255,255),(255,0,0),(10,20,30) if kind=="palette-index" else (132,137,142),(255,255,255)]
    else:
        im=Image.new("1",size,1);pix=[1,0,1,0];opts={"transparency":0};expected=[(255,255,255)]*4
    for i,p in enumerate(pix):im.putpixel((box[0]+i,box[1]),p)
    path=save(tmp_path,im,**opts);del im
    p=save(tmp_path,Image.fromarray(np.asarray([expected],np.uint8)),"expected.png")
    inv=measure_color_palette(path,crop=crop(size,box));want=measure_color_palette(p)
    assert strip_provenance(inv)==want and inv["region"]["box_pixels"]==box
    q=[{"color":c,"crop":crop(size,box)} for c in [*colors, *["#%02x%02x%02x"%e for e in expected]]][:8]
    assert [strip_provenance(r) for r in measure_color_regions_batch(path,q)["results"]]==measure_color_regions_batch(p,[{"color":v["color"]} for v in q])["results"]


def chunk(tag,data):
    return struct.pack(">I",len(data))+tag+data+struct.pack(">I",zlib.crc32(tag+data)&0xffffffff)


@pytest.mark.parametrize("depth",[2,4])
def test_actual_low_bit_gray_key_large_crop(tmp_path,depth):
    w,h=2048,2049;maximum=(1<<depth)-1;v=np.arange(w,dtype=np.uint8)%(maximum+1)
    row=np.packbits(((v[:,None]>>np.arange(depth-1,-1,-1))&1).astype(np.uint8).reshape(-1)).tobytes()
    raw=(b"\0"+row)*h;header=struct.pack(">2I5B",w,h,depth,0,0,0,0);p=tmp_path/"key.png"
    p.write_bytes(b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",header)+chunk(b"tRNS",struct.pack(">H",1))+chunk(b"IDAT",zlib.compress(raw))+chunk(b"IEND",b""))
    box=[0,0,maximum+1,1];r=measure_color_palette(p,crop=crop((w,h),box))
    expected=[(value*(255//maximum) if value!=1 else 255) for value in range(maximum+1)]
    # Key 1 composites to the same white sample as the highest code.
    assert r["colors"][0]=={"color":"#ffffff","pixels":2} and r["distinct_colors"]==maximum
    assert sorted((int(e["color"][1:3],16),e["pixels"]) for e in r["colors"])==[(x,expected.count(x)) for x in sorted(set(expected))]


def test_large_batch_duplicate_crop_and_close_before_measurement(tmp_path,monkeypatch):
    size=(2001,2000);p=save(tmp_path,Image.new("RGB",size,(1,2,3)));box=[5,8,9,10];box2=[12,13,15,18]
    source=[];visited=[];opened=[];real=native.load_measured_source;real_crop=native._large_crop_rgb;real_measure=native._measure
    def load(im,**kw):
        source.append(im);return real(im,**kw)
    def copied(im,b,*a):
        visited.append(b);return real_crop(im,b,*a)
    def measure(rgb,*a):
        assert len(source)==1
        with pytest.raises(ValueError,match="closed image"):source[0].getpixel((0,0))
        opened.append(rgb.shape);return real_measure(rgb,*a)
    monkeypatch.setattr(native,"load_measured_source",load);monkeypatch.setattr(native,"_large_crop_rgb",copied);monkeypatch.setattr(native,"_measure",measure)
    q=[{"color":"#010203","crop":crop(size,box)},{"color":"#ffffff","crop":crop(size,box)},{"color":"#010203","crop":crop(size,box2)},{"color":"#010203","crop":crop(size,box)}]
    r=measure_color_regions_batch(p,q)["results"]
    assert visited==[tuple(box),tuple(box2)] and opened==[(2,4,3),(2,4,3),(5,3,3),(2,4,3)]
    assert r[0]==r[-1] and r[0] is not r[-1] and r[2]["matched_pixels"]==15
    r[0]["region"]["box_pixels"][0]=99;assert r[-1]["region"]["box_pixels"]==box


def test_large_roi_caps_and_invalid_options_before_decoder(tmp_path,monkeypatch):
    size=(4000,2250);p=save(tmp_path,Image.new("RGB",size,"white"));over=_header_only_png(tmp_path/"over.png",(4000,2251));side=_header_only_png(tmp_path/"side.png",(4097,10));depth=_header_only_png(tmp_path/"rgb16.png",size,16,2);gray=_header_only_png(tmp_path/"gray16.png",size,16,0);tiny=crop(size,[0,0,1,1]);big=crop(size,[0,0,2001,2000]);ok=crop(size,[0,0,2000,2000])
    too_big=tmp_path/"big.bin"
    with too_big.open("wb") as f:f.truncate(32*1024*1024+1)
    gif=save(tmp_path,Image.new("P",(2001,2000)),"large.gif");webp=save(tmp_path,Image.new("RGB",(2001,2000)),"large.webp",lossless=True)
    cmyk=save(tmp_path,Image.new("CMYK",(2001,2000)),"cmyk.jpg")
    animated=save(tmp_path,Image.new("RGB",(2001,2000),"white"),"anim.png",save_all=True,append_images=[Image.new("RGB",(2001,2000),"black")],duration=100)
    real=ImageFile.ImageFile.load;loads=[]
    def load(self,*a,**kw):loads.append(self.size);return real(self,*a,**kw)
    monkeypatch.setattr(ImageFile.ImageFile,"load",load)
    for src,reason in ((over,"input_cap"),(side,"input_cap"),(depth,"unsupported_sample_depth"),(gray,"unsupported_sample_depth"),(too_big,"source_bytes_cap"),(gif,"input_cap"),(webp,"input_cap"),(cmyk,"unsupported_mode"),(animated,"animated_image")):
        a=measure_color_regions(src,"#ffffff",crop=tiny);b=measure_color_palette(src,crop=tiny);q=measure_color_regions_batch(src,[{"color":"#ffffff","crop":tiny}]);assert a["reason"]==b["reason"]==q["results"][0]["reason"]==reason and loads==[]
        jsonschema.validate(a,OUTPUT_SCHEMAS["measure_color_regions"]);jsonschema.validate(b,OUTPUT_SCHEMAS["measure_color_palette"])
    a=measure_color_regions(p,"#ffffff",crop=big);b=measure_color_palette(p,crop=big);q=measure_color_regions_batch(p,[{"color":"#ffffff","crop":tiny},{"color":"#ffffff","crop":big}]);assert a["reason"]==b["reason"]=="crop_cap" and all(r["reason"]=="crop_cap" for r in q["results"]) and loads==[]
    assert a["image_size"]==b["image_size"]==list(size) and "region" not in a and "region" not in b
    assert "Choose a smaller region" in native.render_color_regions(a) and "Choose a smaller region" in palette.render_color_palette(b)
    ordinary_refusal = native.render_color_regions(measure_color_regions(p,"#ffffff"))
    assert "reason: input_cap" in ordinary_refusal and "Choose a smaller region" not in ordinary_refusal
    assert measure_color_regions_batch(p,[{"color":"#ffffff","crop":tiny},{"color":"#ffffff"}])["results"][0]["reason"]=="input_cap"
    with pytest.raises(ValueError,match="8000000 measured pixels"):
        measure_color_regions_batch(p,[{"color":"#ffffff","crop":ok},{"color":"#ffffff","crop":ok},{"color":"#ffffff","crop":tiny}])
    for fn,args in ((measure_color_regions,(p,"#ffffff")),(measure_color_palette,(p,))):
        with pytest.raises(ValueError,match="smaller than 1x1"):fn(*args,crop=[0,0,1e-8,1e-8])
    with monkeypatch.context() as m:
        m.setattr(native,"_crop_box",lambda *a:(0,0,4001,1))
        with pytest.raises(ValueError,match="outside native source bounds"):measure_color_regions(p,"#ffffff",crop=tiny)
    class Unread:
        def __fspath__(self):pytest.fail("invalid options reached source")
    with pytest.raises(ValueError):measure_color_regions(Unread(),"#ffffff",crop=[0,0,1.1,1])
    with pytest.raises(ValueError):measure_color_palette(Unread(),crop=[0,0,1.1,1])
    with pytest.raises(ValueError):measure_color_regions_batch(Unread(),[{"color":"#ffffff","crop":tiny},{"color":"#ffffff","crop":[0,0,1.1,1]}])
    monkeypatch.setattr(Image,"MAX_IMAGE_PIXELS",8_999_999)
    with pytest.warns(Image.DecompressionBombWarning),pytest.raises(ValueError,match="exceeds 8999999 pixels"):measure_color_palette(p,crop=tiny)
    assert loads==[]


def test_large_source_single_frame_apng_and_late_key(tmp_path,monkeypatch):
    w,h=2001,2000;header=struct.pack(">2I5B",w,h,8,2,0,0,0);raw=(b"\0"+b"\x01\x02\x03"*w)*h;data=chunk(b"IDAT",zlib.compress(raw));sig=b"\x89PNG\r\n\x1a\n";end=chunk(b"IEND",b"");p=tmp_path/"one-apng.png"
    p.write_bytes(sig+chunk(b"IHDR",header)+chunk(b"acTL",struct.pack(">II",1,0))+chunk(b"fcTL",struct.pack(">IIIIIHHBB",0,w,h,0,0,1,1,0,0))+data+end)
    real=ImageFile.ImageFile.load;loads=[]
    def load(im,*a,**k):loads.append(im.size);return real(im,*a,**k)
    monkeypatch.setattr(ImageFile.ImageFile,"load",load)
    assert measure_color_palette(p,crop=[0,0,.001,.001])["reason"]=="animated_image" and loads==[]
    late=tmp_path/"late.png";late.write_bytes(sig+chunk(b"IHDR",header)+data+chunk(b"tRNS",struct.pack(">3H",1,2,3))+end)
    with pytest.raises(ValueError,match="transparency key encountered after image data"):measure_color_palette(late,crop=[0,0,.001,.001])
    assert loads


@pytest.mark.parametrize("reason",["animated_image","decoded_size_changed","unsupported_mode"])
def test_large_defensive_decoder_contract_disagreement(tmp_path,monkeypatch,reason):
    p=save(tmp_path,Image.new("RGB",(2001,2000),"white"))
    def unexpected(im,**kwargs):
        if reason=="animated_image":return None,None,{"frame":1}
        if reason=="decoded_size_changed":im._size=(2000,2000)
        else:im._mode="CMYK"
        return None,None,None
    monkeypatch.setattr(native,"load_measured_source",unexpected)
    assert measure_color_palette(p,crop=[0,0,.1,.1])["reason"]==reason


def test_large_custom_decoder_keeps_original_cap(tmp_path,monkeypatch):
    p=save(tmp_path,Image.new("RGB",(2001,2000),"white"));real=Image.open
    class CustomPNG(PngImagePlugin.PngImageFile):pass
    def opened(*a,**kw):
        im=real(*a,**kw);im.__class__=CustomPNG;return im
    monkeypatch.setattr(Image,"open",opened)
    assert measure_color_palette(p,crop=[0,0,.1,.1])["reason"]=="input_cap"


def test_large_native_color_cli_mcp_schema(tmp_path,capsys):
    p=save(tmp_path,Image.new("RGB",(2001,2000),(1,2,3)));c=crop((2001,2000),[5,8,9,10]);queries=[{"color":"#010203","crop":c},{"color":"#ffffff","crop":c}]
    for name,args,flags,expected in (
        ("measure_color_regions",{"color":"#010203","crop":c},["--measure-color","#010203","--crop",*map(str,c)],measure_color_regions(p,"#010203",crop=c)),
        ("measure_color_palette",{"crop":c},["--measure-color-palette","--crop",*map(str,c)],measure_color_palette(p,crop=c)),
        ("measure_color_regions_batch",{"queries":queries},["--measure-colors",json.dumps(queries)],measure_color_regions_batch(p,queries))):
        jsonschema.validate(expected,OUTPUT_SCHEMAS[name]);assert main([str(p),*flags,"-f","json"])==0;assert json.loads(capsys.readouterr().out)==expected
        r=mcp_server.handle_message({"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":name,"arguments":{"source":str(p),"format":"json",**args}}})["result"]
        assert not r["isError"] and json.loads(r["content"][0]["text"])==expected


@pytest.mark.parametrize("path_kind",["large-success","large-refusal","large-error","ordinary"])
def test_owned_large_source_context_exit_precedes_explicit_close(tmp_path,monkeypatch,path_kind):
    size=(2001,2000) if path_kind!="ordinary" else (10,10)
    path=save(tmp_path,Image.new("RGB",size,(1,2,3)))
    events=[];real_exit=PngImagePlugin.PngImageFile.__exit__;real_close=PngImagePlugin.PngImageFile.close;real_measure=native._measure
    def managed_exit(im,*a):
        # Pillow10.4's actual managed exit raises if the core was already
        # explicitly closed. Exercise the required release order on any Pillow.
        assert not any(k=="explicit_close" and i==id(im) for k,i in events)
        events.append(("context_exit",id(im)));return real_exit(im,*a)
    def explicit_close(im,*a):
        events.append(("explicit_close",id(im)));return real_close(im,*a)
    def measure(rgb,*a):
        if path_kind=="large-success":assert [k for k,_ in events]==["context_exit","explicit_close"]
        return real_measure(rgb,*a)
    monkeypatch.setattr(PngImagePlugin.PngImageFile,"__exit__",managed_exit)
    monkeypatch.setattr(PngImagePlugin.PngImageFile,"close",explicit_close)
    monkeypatch.setattr(native,"_measure",measure)
    if path_kind=="large-error":
        with pytest.raises(ValueError,match="smaller than 1x1"):
            measure_color_regions(path,"#010203",crop=[0,0,1e-8,1e-8])
    else:
        r=measure_color_regions(path,"#010203",crop=[0,0,1,1] if path_kind=="large-refusal" else [0,0,.1,.1])
        assert r["status"]==("abstain" if path_kind=="large-refusal" else "measured")
    assert [k for k,_ in events]==(["context_exit"] if path_kind=="ordinary" else ["context_exit","explicit_close"])
