"""Independent PNG chunk fixtures for the bounded explicit APNG path."""
from __future__ import annotations
import struct,zlib
from pathlib import Path
import numpy as np
from PIL import Image
import pytest
from blindsight import extract, locate_image, compare_images
from blindsight.apng import decode_apng
from blindsight.context import load_context
from blindsight.mcp_server import _extract_from_source

SIG=b"\x89PNG\r\n\x1a\n"
def chunk(t,d):return struct.pack(">I",len(d))+t+d+struct.pack(">I",zlib.crc32(t+d)&0xffffffff)
def solid(w,h,rgba):return np.tile(np.asarray(rgba,np.uint8),(h,w,1))
def pack(a):return zlib.compress(b"".join(b"\0"+r.tobytes() for r in a))
def make(path,frames,poster=None,exif=None):
    w,h=48,40
    data=SIG+chunk(b"IHDR",struct.pack(">IIBBBBB",w,h,8,6,0,0,0))+chunk(b"acTL",struct.pack(">II",len(frames),7))
    seq=0
    if poster is not None:data+=chunk(b"IDAT",pack(poster))
    for i,(x,y,a,d,b) in enumerate(frames):
        fh,fw=a.shape[:2]
        data+=chunk(b"fcTL",struct.pack(">IIIIIHHBB",seq,fw,fh,x,y,3,0,d,b));seq+=1
        if i==0 and poster is None:data+=chunk(b"IDAT",pack(a))
        else:
            compressed=pack(a);mid=len(compressed)//2
            for part in (compressed[:mid],compressed[mid:]):
                data+=chunk(b"fdAT",struct.pack(">I",seq)+part);seq+=1
    if exif is not None:data+=chunk(b"eXIf",exif)
    path.write_bytes(data+chunk(b"IEND",b""))
    return path

def test_poster_partial_first_and_previous_disposal(tmp_path):
    p=tmp_path/"poster.png"
    poster=solid(48,40,[0,0,255,255])
    first=solid(14,12,[255,32,12,127]);second=solid(15,11,[20,220,0,255])
    make(p,[(4,4,first,2,1),(28,24,second,0,1)],poster)
    ctx=load_context(str(p),composite_alpha=True,frame_index=1)
    expected=np.zeros((40,48,4),np.uint8);expected[4:16,4:18]=first
    np.testing.assert_array_equal(np.asarray(ctx.pil),expected)
    assert ctx.source_frame=={"format":"APNG","animation_status":"animated","decoder_frame_index":1,
       "animation_frame_index":0,"frame_role":"animation-frame","has_default_image":True,
       "decoder_frame_count":3,"duration_ms":30.0,"loop_field":7,"loop_field_kind":"apng-num-plays"}
    assert ctx.visual_pil.getpixel((4,4))==(255,144,134)
    assert ctx.image_view["alpha_partial_pixels"]==168
    later=load_context(str(p),composite_alpha=True,frame_index=2)
    expected[:]=0;expected[24:35,28:43]=second
    np.testing.assert_array_equal(np.asarray(later.pil),expected)
    # Both full image and MCP crop match a separately created static image.
    ref=tmp_path/"ref.png";Image.fromarray(expected).save(ref)
    d=extract(str(p),modules=["stats","colors"],frame_index=2)
    assert d.to_json()["modules"]==extract(str(ref),modules=["stats","colors"]).to_json()["modules"]
    crop=_extract_from_source(str(p),modules=["stats","colors"],crop=(.25,.25,.9,.9),frame_index=2)
    reference=Image.fromarray(expected).crop((12,10,43,36));reference.save(ref)
    assert crop.to_json()["modules"]==extract(str(ref),modules=["stats","colors"]).to_json()["modules"]
    assert crop.source_frame==d.source_frame and crop.region["box_pixels"]==[12,10,43,36]
    # The unchanged default and pairwise frame-zero behavior still see blue.
    assert load_context(str(p),composite_alpha=True).visual_pil.convert("RGB").getpixel((0,0))==(0,0,255)

def test_partial_alpha_overlap_refuses_prefix(tmp_path):
    p=make(tmp_path/"partial.png",[(0,0,solid(48,40,[255,0,0,128]),0,0),
        (8,8,solid(12,12,[0,255,0,128]),0,1),(0,0,solid(48,40,[0,0,0,255]),0,0)])
    for i in (1,2):
        with pytest.raises(ValueError,match="partial-alpha OVER"):
            extract(str(p),frame_index=i,modules=["stats"])
        with pytest.raises(ValueError,match="partial-alpha OVER"):
            _extract_from_source(str(p),modules=["stats"],crop=(0,0,.5,.5),frame_index=i)
    assert extract(str(p),modules=["stats"]).source_frame["decoder_frame_index"]==0

def test_selected_exif_after_data_native_only(tmp_path):
    exif=Image.Exif();exif[274]=6;exif[271]="Fixture"
    raw=exif.tobytes();assert raw.startswith(b"Exif\0\0")
    p=make(tmp_path/"oriented.png",[(0,0,solid(48,40,[20,40,60,255]),0,0),
        (6,5,solid(18,12,[100,10,220,255]),0,0)],exif=raw[6:])
    ctx=load_context(str(p),composite_alpha=True,frame_index=1)
    assert ctx.pil.getexif().get(274)==6 and ctx.pil.getexif().get(271)=="Fixture"
    assert ctx.source_orientation["code"]==6 and ctx.source_orientation["exif_applied"] is False
    assert ctx.pil.size==(48,40) and ctx.visual_pil.getpixel((6,5))==(100,10,220)
    with pytest.raises(ValueError):
        load_context(str(p),composite_alpha=True,frame_index=1,coordinate_frame="display")
    crop=_extract_from_source(str(p),modules=["stats"],crop=(0,0,.5,.5),frame_index=1)
    assert crop.source_orientation==ctx.source_orientation and crop.region["coordinate_frame"]=="crop-local-encoded"

def test_caps_and_invalid_stream(tmp_path,monkeypatch):
    p=make(tmp_path/"good.png",[(0,0,solid(48,40,[1,2,3,255]),0,0),
        (0,0,solid(48,40,[2,3,4,255]),0,0)])
    raw=p.read_bytes()
    with pytest.raises(ValueError,match="outside"):
        decode_apng(raw,2)
    with pytest.raises(ValueError,match="frame_index cap"):
        decode_apng(raw,32)
    with pytest.raises(ValueError,match="CRC"):
        decode_apng(raw[:29]+bytes([raw[29]^1])+raw[30:],1)
    from blindsight import apng
    monkeypatch.setattr(apng,"MAX_APNG_CHUNKS",3)
    with pytest.raises(ValueError,match="chunk cap"):decode_apng(raw,1)
    monkeypatch.setattr(apng,"MAX_APNG_CHUNKS",16384)
    monkeypatch.setattr(apng,"MAX_APNG_FRAMES",1)
    with pytest.raises(ValueError,match="frame count cap"):decode_apng(raw,1)
    monkeypatch.setattr(apng,"MAX_APNG_FRAMES",4096)
    monkeypatch.setattr(apng,"MAX_APNG_CANVAS_PIXELS",100)
    with pytest.raises(ValueError,match="canvas"):decode_apng(raw,1)
    monkeypatch.setattr(apng,"MAX_APNG_CANVAS_PIXELS",4_000_000)
    monkeypatch.setattr(apng,"MAX_FRAME_WORK_PIXELS",2500)
    with pytest.raises(ValueError,match="cumulative"):decode_apng(raw,1)
    with p.open("ab") as f:f.truncate(16*1024*1024+1)
    with pytest.raises(ValueError,match="source exceeds"):
        extract(str(p),frame_index=1,modules=["stats"])
