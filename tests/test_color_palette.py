"""Native exact RGB inventory, deterministic ties and independently counted tails."""
from collections import Counter
import json

import jsonschema
import numpy as np
from PIL import Image
import pytest

from blindsight import measure_color_palette,measure_color_regions,mcp_server
from blindsight import color_regions as native
from blindsight.cli import main
from blindsight.color_palette import render_color_palette
from blindsight.mcp_schemas import OUTPUT_SCHEMAS


def save(tmp_path,a,name="x.png"):
    p=tmp_path/name
    Image.fromarray(a).save(p)
    return p


def scalar(arr,limit):
    histogram=Counter(tuple(map(int,p)) for row in arr for p in row)
    pairs=sorted(histogram.items(),key=lambda p:(-p[1],p[0]))[:limit]
    total=sum(histogram.values());listed=sum(n for c,n in pairs)
    return {"measured_pixels":total,"distinct_colors":len(histogram),
            "colors":[{"color":"#%02x%02x%02x"%c,"pixels":n} for c,n in pairs],
            "colors_complete":len(pairs)==len(histogram),"listed_fraction":listed/total,
            "omitted_colors":len(histogram)-len(pairs),"omitted_pixels":total-listed}


@pytest.mark.parametrize("limit",[1,3,16,64])
def test_independent_scalar_random_and_native_crop(tmp_path,limit):
    rng=np.random.default_rng(19)
    for i in range(12):
        w,h=map(int,rng.integers(3,20,size=2))
        colors=rng.integers(0,256,size=(20,3),dtype=np.uint8)
        arr=colors[rng.integers(0,len(colors),size=(h,w))]
        p=save(tmp_path,arr)
        for box in [(0,0,w,h),(1,1,w-1,h-1),(w-1,h-1,w,h)]:
            x,y,X,Y=box
            crop=[x/w,y/h,X/w,Y/h]
            wanted=scalar(arr[y:Y,x:X],limit)
            a=measure_color_palette(p,limit=limit,crop=crop)
            assert {k:a[k] for k in wanted}==wanted
            assert a["image_size"]==[X-x,Y-y]
            assert a["region"]=={"original_width":w,"original_height":h,"box_pixels":list(box)}
            assert a["coordinate_frame"]=="crop-local-decoded-image-pixel-edges"


def test_ties_rare_and_region_parity(tmp_path):
    a=np.array([[[255,0,0]]*10+[[0,255,0]]*5+[[0,0,255]]*5+[[1,1,1]]*5+[[255,255,255]]*2],np.uint8)
    p=save(tmp_path,a)
    out=measure_color_palette(p,limit=3)
    assert out["colors"]==[{"color":"#ff0000","pixels":10},{"color":"#0000ff","pixels":5},{"color":"#00ff00","pixels":5}]
    assert out["omitted_colors"]==2 and out["omitted_pixels"]==7 and out["listed_fraction"]==20/27
    assert not out["colors_complete"] and out["image_size"]==[27,1] and "region" not in out
    for c in out["colors"]:
        assert c["pixels"]==measure_color_regions(p,c["color"])["matched_pixels"]
    full=measure_color_palette(p)
    assert full["colors_complete"] and full["listed_fraction"]==1 and full["omitted_pixels"]==0


def test_ties_across_chunk_boundary(tmp_path):
    # 65,536 low codes occur once, next 64 occur twice. The cutoff ties
    # do not appear until the second sorted-color chunk.
    first=np.arange(65536,dtype=np.uint32)
    high=np.repeat(np.arange(65536,65600,dtype=np.uint32),2)
    ids=np.concatenate([high[::-1],first[::-1]])
    a=np.stack([(ids>>16).astype(np.uint8),(ids>>8).astype(np.uint8),ids.astype(np.uint8)],axis=1).reshape(513,128,3)
    p=save(tmp_path,a)
    out=measure_color_palette(p,limit=64)
    assert out["distinct_colors"]==65600 and out["colors"]==[{"color":f"#{i:06x}","pixels":2} for i in range(65536,65600)]
    assert out["omitted_colors"]==65536 and out["omitted_pixels"]==65536


def test_near_max_unique_and_no_component_allocations(tmp_path,monkeypatch):
    h,w=976,4096;n=h*w
    ids=np.arange(n,dtype=np.uint32)[::-1].reshape(h,w)
    a=np.stack([(ids>>16).astype(np.uint8),(ids>>8).astype(np.uint8),ids.astype(np.uint8)],axis=-1)
    p=save(tmp_path,a);del a,ids
    count=[];loader=native.load_measured_source
    def load(*args,**kwargs):
        count.append(1);return loader(*args,**kwargs)
    monkeypatch.setattr(native,"load_measured_source",load)
    monkeypatch.setattr(native,"_label_mask",lambda *a:pytest.fail("label allocation for exact palette"))
    out=measure_color_palette(p,limit=64)
    assert count==[1] and out["distinct_colors"]==n and out["measured_pixels"]==n
    assert out["colors"]==[{"color":f"#{i:06x}","pixels":1} for i in range(64)]
    assert out["omitted_pixels"]==out["omitted_colors"]==n-64
    jsonschema.validate(out,OUTPUT_SCHEMAS["measure_color_palette"])


@pytest.mark.parametrize("opts",[
    {"limit":0},{"limit":65},{"limit":True},{"limit":16.0},{"limit":None},
    {"crop":[0,0,0,1]},{"crop":[False,0,1,1]},{"crop":[0,0,1.01,1]},
    {"crop":[0,0,float("nan"),1]},{"crop":"bad"},
])
def test_invalid_options_precede_source(opts):
    class Unread:
        def __fspath__(self):pytest.fail("invalid options reached the source")
    with pytest.raises(ValueError):measure_color_palette(Unread(),**opts)


def test_crop_rounded_empty_predecode(tmp_path,monkeypatch):
    p=save(tmp_path,np.zeros((3,3,3),np.uint8))
    monkeypatch.setattr(native,"load_measured_source",lambda *a,**k:pytest.fail("decoded empty crop"))
    with pytest.raises(ValueError):measure_color_palette(p,crop=[0,0,.001,1])


@pytest.mark.parametrize("name",["unsupported.tiff","animated.gif","oversize.png","area.png","bytes.png"])
def test_native_abstain_no_inventory(tmp_path,name):
    p=tmp_path/name
    if name=="animated.gif":
        Image.new("RGB",(3,3),"red").save(p,save_all=True,append_images=[Image.new("RGB",(3,3),"blue")])
    elif name=="bytes.png":
        with p.open("wb") as fh:fh.truncate(32*1024*1024+1)
    else:
        size=(4097,1) if name=="oversize.png" else (4000,2251) if name=="area.png" else (3,3)
        Image.new("RGB",size,"red").save(p)
    out=measure_color_palette(p,crop=[0,0,.5,.5])
    assert out["status"]=="abstain" and out["colors"]==[] and not out["colors_complete"]
    assert out["reason"]==measure_color_regions(p,"#ff0000")["reason"]
    assert all(out[key] is None for key in ("measured_pixels","distinct_colors","listed_fraction","omitted_colors","omitted_pixels"))
    assert "region" not in out and (out["image_size"] is None)==(name=="bytes.png")
    assert out["reason"] in render_color_palette(out)
    jsonschema.validate(out,OUTPUT_SCHEMAS["measure_color_palette"])


def test_alpha_key_gray16_and_native_orientation(tmp_path):
    p=save(tmp_path,np.array([[[1,2,3,0],[200,2,3,0],[255,0,0,128],[255,0,0,255],[255,255,255,255]]],np.uint8))
    a=measure_color_palette(p)
    assert a["colors"]==[{"color":"#ffffff","pixels":3},{"color":"#ff0000","pixels":1},{"color":"#ff7f7f","pixels":1}]
    pal=Image.new("P",(5,1));pal.putpalette([1,2,3,1,2,3,4,5,6]+[0]*759)
    pal.putdata([0,0,1,2,2]);p=tmp_path/"p.png";pal.save(p,transparency=bytes([0,255,128]))
    a=measure_color_palette(p)
    assert a["colors"]==[{"color":"#818282","pixels":2},{"color":"#ffffff","pixels":2},{"color":"#010203","pixels":1}]
    gray=save(tmp_path,np.array([[0,32768,65535]],np.uint16),"gray.png")
    assert measure_color_palette(gray)["colors"]==[{"color":"#000000","pixels":1},{"color":"#808080","pixels":1},{"color":"#ffffff","pixels":1}]
    im=Image.new("RGB",(5,3),"red");exif=im.getexif();exif[274]=6;p=tmp_path/"native.jpg";im.save(p,exif=exif)
    with Image.open(p) as decoded:color="#%02x%02x%02x"%decoded.getpixel((0,0))
    a=measure_color_palette(p,crop=[.8,2/3,1,1])
    assert a["region"]["original_width"]==5 and a["region"]["original_height"]==3
    assert not a["exif_applied"] and a["colors"]==[{"color":color,"pixels":1}]


def call(args):
    return mcp_server.handle_message({"jsonrpc":"2.0","id":1,"method":"tools/call",
        "params":{"name":"measure_color_palette","arguments":args}})["result"]


def test_transports_and_schema(tmp_path,capsys):
    p=save(tmp_path,np.array([[[17,34,51],[0,0,0],[17,34,51]]],np.uint8))
    wanted=measure_color_palette(p,crop=[0,0,1,1],limit=1)
    args=[str(p),"--measure-color-palette","--palette-limit","1","--crop","0","0","1","1"]
    assert main(args+["-f","json"])==0
    assert json.loads(capsys.readouterr().out)==wanted
    assert main(args)==0
    assert capsys.readouterr().out.strip()==render_color_palette(wanted)
    assert json.loads(call({"source":str(p),"limit":1,"crop":[0,0,1,1],"format":"json"})["content"][0]["text"])==wanted
    assert call({"source":str(p),"limit":1,"crop":[0,0,1,1]})["content"][0]["text"]==render_color_palette(wanted)
    full=measure_color_palette(p)
    assert main([str(p),"--measure-color-palette","-f","json"])==0
    assert json.loads(capsys.readouterr().out)==full
    assert json.loads(call({"source":str(p),"format":"json"})["content"][0]["text"])==full
    assert "native source" not in render_color_palette(full)
    for bad in [{"format":"yaml"},{"source":12},{"unknown":1},{"crop":None},{"limit":False}]:
        assert call({"source":str(p),**bad})["isError"]
    assert main([str(p),"--palette-limit","1","-m","stats"])==2
    assert main([str(p),"--measure-color-palette","--modules","stats"])==2
    assert main([str(p),"--measure-color-palette","--color-tolerance","1"])==2
    assert main([str(p),"--measure-color-palette","--palette-limit","0"])==1
    schema=OUTPUT_SCHEMAS["measure_color_palette"];jsonschema.validate(wanted,schema)
    wrong=wanted|{"omitted_colors":0}
    with pytest.raises(jsonschema.ValidationError):jsonschema.validate(wrong,schema)
    wrong=full|{"omitted_pixels":1}
    with pytest.raises(jsonschema.ValidationError):jsonschema.validate(wrong,schema)
