"""Native color predicate and opt-in interface regressions."""
import io
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
import pytest

from blindsight import extract, measure_color_regions, mcp_server
from blindsight.cli import main
from blindsight.color_regions import render_color_regions


def save(tmp_path, image, name="sample.png", **kwargs):
    path = tmp_path / name
    image.save(path, **kwargs)
    return path


def test_native_geometry_and_filter(tmp_path):
    a = np.full((20, 30, 3), 255, np.uint8)
    a[1, 2] = a[2, 3] = a[3, 4] = (10, 20, 30)
    a[5:8, 10:13] = (10, 20, 30)
    a[6, 11] = (255, 255, 255)
    a[14, 20] = (15, 15, 35)
    a[14, 21] = (16, 15, 35)
    p = save(tmp_path, Image.fromarray(a))
    exact = measure_color_regions(p, "#0A141E")
    assert exact["color"] == "#0a141e" and exact["matched_pixels"] == 11
    assert exact["components"] == exact["eligible_components"] == 2
    assert [r["box_pixels"] for r in exact["regions"]] == [[2,1,5,4], [10,5,13,8]]
    assert [r["pixels"] for r in exact["regions"]] == [3,8]
    assert exact["regions"][0]["bbox"] == [2/30,1/20,5/30,4/20]
    t = measure_color_regions(p, "#0a141e", tolerance=5, min_pixels=4)
    assert t["matched_pixels"] == 12 and t["components"] == 3 and t["eligible_components"] == 1
    assert t["regions_complete"] and t["regions"][0]["pixels"] == 8
    assert measure_color_regions(p, "#ff00ff")["status"] == "no_match"


@pytest.mark.parametrize("width,height", [(1,1),(1,137),(137,1),(2,2),(128,129),(129,257)])
def test_full_raster_bounds(tmp_path,width,height):
    p=save(tmp_path,Image.new("RGB",(width,height),(0,36,255)))
    d=measure_color_regions(p,"#000000",tolerance=255)
    assert d["matched_fraction"] == 1.0 and d["components"] == 1
    assert d["regions"] == [{"box_pixels":[0,0,width,height],"bbox":[0.,0.,1.,1.],"pixels":width*height}]


@pytest.mark.parametrize("color", ["#abc","abc123","#gg0000","#123456\n","#12345678",None,123])
def test_strict_color(tmp_path,color):
    p=save(tmp_path,Image.new("RGB",(1,1),"black"))
    with pytest.raises(ValueError,match="#RRGGBB"):
        measure_color_regions(p,color)


@pytest.mark.parametrize("tolerance", [-1,256,1.0,True,None,float('nan')])
def test_strict_tolerance(tmp_path,tolerance):
    p=save(tmp_path,Image.new("RGB",(1,1),"black"))
    with pytest.raises(ValueError,match="tolerance"):
        measure_color_regions(p,"#000000",tolerance=tolerance)


@pytest.mark.parametrize("minimum", [0,-1,4000001,1.0,True,None])
def test_strict_minimum(tmp_path,minimum):
    p=save(tmp_path,Image.new("RGB",(1,1),"black"))
    with pytest.raises(ValueError,match="min_pixels"):
        measure_color_regions(p,"#000000",min_pixels=minimum)


def test_alpha_matches_integer_oracle(tmp_path):
    rng=np.random.default_rng(842)
    a=rng.integers(0,256,(19,256,4),dtype=np.uint8)
    a[:,:,3]=np.arange(256,dtype=np.uint8)
    p=save(tmp_path,Image.fromarray(a,"RGBA"))
    wide=a.astype(np.uint32);alpha=wide[:,:,3:4]
    rgb=((wide[:,:,:3]*alpha+255*(255-alpha)+127)//255).astype(np.int16)
    for color,tol in [((255,255,255),0),((127,127,127),20),((185,185,185),25),
                      ((0,0,0),255),((int(rgb[10,96,0]),int(rgb[10,96,1]),int(rgb[10,96,2])),0)]:
        query="#%02x%02x%02x"%color
        d=measure_color_regions(p,query,tolerance=tol)
        assert d["matched_pixels"] == int(np.all(np.abs(rgb-np.array(color))<=tol,axis=2).sum())
    # Hidden RGB cannot be exposed as a visual match.
    p=save(tmp_path,Image.new("RGBA",(17,2),(1,2,3,0)),name="hidden.png")
    assert measure_color_regions(p,"#010203")["matched_pixels"]==0
    assert measure_color_regions(p,"#ffffff")["matched_pixels"]==34


@pytest.mark.parametrize("key",[0,1])
def test_binary_png_key(tmp_path,key):
    # Actual 1-bit source key. Pillow versions normalize white differently.
    im=Image.fromarray(np.array([[False,True,False,True]],dtype=bool))
    p=save(tmp_path,im,transparency=key)
    d=measure_color_regions(p,"#ffffff")
    assert d["matched_pixels"]==(2 if key==1 else 4)
    assert measure_color_regions(p,"#000000")["matched_pixels"]==(2 if key==1 else 0)


def test_palette_alpha(tmp_path):
    im=Image.new("P",(3,1));im.putpalette([0,255,0,255,0,0,0,0,0]+[0]*759)
    im.putdata([0,1,2]);p=save(tmp_path,im,transparency=bytes([0,255,128]))
    assert measure_color_regions(p,"#00ff00")["matched_pixels"]==0
    assert measure_color_regions(p,"#ffffff")["matched_pixels"]==1
    assert measure_color_regions(p,"#ff0000")["matched_pixels"]==1
    assert measure_color_regions(p,"#7f7f7f")["matched_pixels"]==1


def test_16bit_key_refused(tmp_path):
    # Construct a valid truecolor PNG with an exact 16-bit transparency key.
    import struct,zlib
    def chunk(name,data):
        return struct.pack(">I",len(data))+name+data+struct.pack(">I",zlib.crc32(name+data)&0xffffffff)
    p=tmp_path/"key.png"
    p.write_bytes(b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",2,1,16,2,0,0,0))
                  +chunk(b"tRNS",struct.pack(">3H",1000,2000,3000))
                  +chunk(b"IDAT",zlib.compress(b"\0"+struct.pack(">6H",1000,2000,3000,1000,2000,3001)))
                  +chunk(b"IEND",b""))
    with pytest.raises(ValueError,match="16-bit PNG transparency"):
        measure_color_regions(p,"#ffffff")


@pytest.mark.parametrize("name", ["still.gif","still.webp","still.jpg","still.png"])
def test_still_supported(tmp_path,name):
    p=save(tmp_path,Image.new("RGB",(10,6),(29,55,81)),name=name)
    with Image.open(p) as im:
        color="#%02x%02x%02x"%im.convert("RGB").getpixel((3,3))
    d=measure_color_regions(p,color)
    assert d["matched_pixels"]==60 and d["regions"][0]["box_pixels"]==[0,0,10,6]


@pytest.mark.parametrize("name", ["multi.gif","multi.webp","multi.png"])
def test_animation_refusal(tmp_path,name):
    a=Image.new("RGB",(8,6),"red");b=Image.new("RGB",(8,6),"blue")
    p=save(tmp_path,a,name=name,save_all=True,append_images=[b],duration=100,loop=0)
    d=measure_color_regions(p,"#ff0000")
    assert d["status"]=="abstain" and d["reason"]=="animated_image" and d["matched_pixels"] is None


@pytest.mark.parametrize("name",["unsupported.tiff","unsupported.bmp"])
def test_unsupported_format(tmp_path,name):
    p=save(tmp_path,Image.new("RGB",(10,10),"red"),name=name)
    d=measure_color_regions(p,"#ff0000")
    assert d["status"]=="abstain" and d["reason"]=="unsupported_format"


def test_raster_caps_and_source_cap(tmp_path):
    for size in [(4097,1),(2001,2000)]:
        p=save(tmp_path,Image.new("RGB",size,"white"))
        d=measure_color_regions(p,"#ffffff")
        assert d["reason"]=="input_cap" and d["matched_pixels"] is None and not d["regions_complete"]
    p=tmp_path/"large-source.bin"
    with p.open("wb") as f:f.truncate(32*1024*1024+1)
    d=measure_color_regions(p,"#ffffff")
    assert d["reason"]=="source_bytes_cap" and d["image_size"] is None


def test_component_cap_aggregates_not_partial(tmp_path):
    a=np.full((40,40,3),255,np.uint8);a[::2,::2]=0
    p=save(tmp_path,Image.fromarray(a));threads=cv2.getNumThreads()
    d=measure_color_regions(p,"#000000")
    assert d["status"]=="component_cap" and d["matched_pixels"]==400
    assert d["components"]==d["eligible_components"]==400 and d["regions"]==[] and not d["regions_complete"]
    filtered=measure_color_regions(p,"#000000",min_pixels=2)
    assert filtered["matched_pixels"]==400 and filtered["components"]==400
    assert filtered["eligible_components"]==0 and filtered["regions_complete"]
    assert cv2.getNumThreads()==threads


def test_encoded_orientation_no_remap(tmp_path):
    a=np.zeros((10,20,3),np.uint8);a[:3,:5]=(255,255,255)
    im=Image.fromarray(a);metadata=im.getexif();metadata[274]=6
    p=save(tmp_path,im,exif=metadata)
    d=measure_color_regions(p,"#ffffff")
    assert d["image_size"]==[20,10] and not d["exif_applied"]
    assert d["regions"][0]["box_pixels"]==[0,0,5,3]


def test_actual_cli_mcp_formats_and_errors(tmp_path,capsys):
    p=save(tmp_path,Image.new("RGB",(11,7),(10,20,30)))
    d=measure_color_regions(p,"#0a141e",tolerance=2,min_pixels=3)
    assert main([str(p),"--measure-color","#0a141e","--color-tolerance","2","--color-min-pixels","3","-f","json"])==0
    assert json.loads(capsys.readouterr().out)==d
    assert main([str(p),"--measure-color","#0a141e","--color-tolerance","2","--color-min-pixels","3"])==0
    assert capsys.readouterr().out.rstrip()==render_color_regions(d)
    assert main([str(p),"--color-tolerance","1"])==2
    assert main([str(p),"--measure-color","#0a141e","-m","regions"])==2
    capsys.readouterr()
    args={"source":str(p),"color":"#0a141e","tolerance":2,"min_pixels":3}
    def call(a):
        r=mcp_server.handle_message({"jsonrpc":"2.0","id":1,"method":"tools/call",
          "params":{"name":"measure_color_regions","arguments":a}})
        return r["result"]
    assert json.loads(call({**args,"format":"json"})["content"][0]["text"])==d
    assert call(args)["content"][0]["text"]==render_color_regions(d)
    for bad in [{"coordinate_frame":"display"},{"tolerance":True},{"color":"red"},{"source":"https://example.com/im.png"},{"format":"xml"}]:
        r=call({**args,**bad});assert r["isError"]
    # New operation is not an extraction module or automatic query.
    assert extract(str(p),modules=["stats"]).get("measure_color_regions") is None


def test_opaque_gray16_query_uses_full_range_not_integer_clipping(tmp_path):
    # Every unsigned sample occurs exactly once in a native 256-by-256 image.
    samples = np.arange(65536,dtype=np.uint16).reshape(256,256)
    p = save(tmp_path,Image.fromarray(samples))
    expected = ((samples.astype(np.uint32)+128)//257).astype(np.uint8)
    for code in (0,1,64,127,128,129,254,255):
        d = measure_color_regions(p,"#%02x%02x%02x"%(code,code,code))
        y,x = np.nonzero(expected==code)
        assert d["matched_pixels"]==len(x)
        assert d["components"]==1 and d["eligible_components"]==1
        assert d["regions"][0]["box_pixels"]==[int(x.min()),int(y.min()),int(x.max()+1),int(y.max()+1)]
    # Native geometry and tolerance are unchanged; no color management.
    d=measure_color_regions(p,"#807f82",tolerance=2)
    assert d["matched_pixels"]==int(((expected>=128)&(expected<=129)).sum())


def test_gray16_query_native_edges_with_nonidentity_exif(tmp_path):
    samples=np.array([[0,32768,65535],[128,32769,65407]],dtype=np.uint16)
    exif=Image.Exif();exif[274]=6
    p=save(tmp_path,Image.fromarray(samples),exif=exif)
    result=measure_color_regions(p,"#808080")
    assert result["image_size"]==[3,2] and result["exif_applied"] is False
    assert result["matched_pixels"]==2
    assert result["regions"][0]["box_pixels"]==[1,0,2,2]


def test_gray16_query_trns_still_refused(tmp_path):
    import struct,zlib
    def chunk(name,data):
        return struct.pack(">I",len(data))+name+data+struct.pack(">I",zlib.crc32(name+data)&0xffffffff)
    p=tmp_path/"gray-key.png"
    p.write_bytes(b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",2,1,16,0,0,0,0))
                  +chunk(b"tRNS",struct.pack(">H",32768))
                  +chunk(b"IDAT",zlib.compress(b"\0"+struct.pack(">2H",32768,32769)))
                  +chunk(b"IEND",b""))
    with pytest.raises(ValueError,match="16-bit PNG transparency"):
        measure_color_regions(p,"#ffffff")
