"""Actual file-backed frame selection, bounded GIF probe, and source-frame scope."""
import base64
import json
import struct
import subprocess
import sys
import zlib
import binascii

import numpy as np
from PIL import Image, ImageDraw, GifImagePlugin
import pytest

from blindsight import extract, locate_image, compare_images, find_occurrences, measure_viewport_overlap
from blindsight import animation
from blindsight.context import load_context
from blindsight.extractor import SelectionError
from blindsight.mcp_server import _extract_from_source


def _frames(path, fmt="gif", *, width=240,height=240):
    frames=[]
    for i,color in enumerate(("red","green","blue","yellow")):
        im=Image.new("RGB",(width,height),"white")
        d=ImageDraw.Draw(im);d.rectangle((10,15,100,100),fill=color)
        d.text((120,120),f"FRAME {i}",fill="black")
        frames.append(im)
    kw={"format":fmt.upper(),"duration":[40,90,160,230],"loop":2,"save_all":True,
        "append_images":frames[1:]}
    if fmt=="webp":
        kw.update(lossless=True,exact=True)
    else:
        kw.update(optimize=False,disposal=[1,2,3,1])
    frames[0].save(path,**kw)
    return frames


@pytest.mark.parametrize("fmt",["gif","webp"])
@pytest.mark.parametrize("index",[0,1,2,3])
def test_selected_frame_scope_raster_and_crop(tmp_path,fmt,index):
    p=tmp_path/f"source.{fmt}";_frames(p,fmt)
    with Image.open(p) as img:
        img.seek(index);expected=np.array(img.convert("RGB"))
    ctx=load_context(str(p),composite_alpha=True,frame_index=index)
    np.testing.assert_array_equal(np.asarray(ctx.visual_pil.convert("RGB")),expected)
    if index:assert ctx.visual_pil.format is None
    d=extract(str(p),modules=["colors"],frame_index=index)
    view=d.source_frame
    assert view["decoder_frame_index"]==index and view["animation_frame_index"]==index
    assert view["animation_status"]=="animated" and view["frame_role"]=="animation-frame"
    assert view["decoder_frame_count"]==(None if fmt=="gif" else 4)
    assert view["duration_ms"]==[40,90,160,230][index] and view["loop_field"]==2
    assert d.to_json()["source_frame"]==view
    assert "only this decoded frame was analyzed" in d.to_text(max_chars=900)
    crop=_extract_from_source(str(p),modules=["colors"],crop=(0,0,.5,.5),frame_index=index)
    ref=tmp_path/"expected.png";Image.fromarray(expected[:120,:120]).save(ref)
    assert crop.source_frame==view
    assert crop.to_json()["modules"]==extract(str(ref),modules=["colors"]).to_json()["modules"]
    assert crop.region["box_pixels"]==[0,0,120,120]


def _chunk(tag,data):
    return struct.pack("!I",len(data))+tag+data+struct.pack("!I",binascii.crc32(tag+data)&0xffffffff)


def _apng_poster(path):
    w,h=48,40
    header=_chunk(b"IHDR",struct.pack("!2I5B",w,h,8,6,0,0,0))+_chunk(b"acTL",struct.pack("!II",1,0))
    data=lambda rgba:zlib.compress((b"\0"+bytes(rgba)*w)*h)
    poster=_chunk(b"IDAT",data([0,0,255,255]))
    frame=_chunk(b"fcTL",struct.pack("!5I2H2B",0,w,h,0,0,1,10,0,0))
    image=_chunk(b"fdAT",struct.pack("!I",1)+data([255,0,0,255]))
    path.write_bytes(b"\x89PNG\r\n\x1a\n"+header+poster+frame+image+_chunk(b"IEND",b""))


def test_apng_poster_notice_and_strict_later_selection(tmp_path):
    p=tmp_path/"poster.png";_apng_poster(p)
    ctx=load_context(str(p),composite_alpha=True)
    assert ctx.visual_pil.convert("RGB").getpixel((0,0))==(0,0,255)
    d=extract(str(p),modules=["colors"]);view=d.source_frame
    assert view["format"]=="APNG" and view["frame_role"]=="default-image"
    assert view["decoder_frame_index"]==0 and view["animation_frame_index"] is None
    assert view["duration_ms"] is None and view["decoder_frame_count"]==2 and view["has_default_image"]
    assert "not an animation frame" in d.to_text()
    assert _extract_from_source(str(p),modules=["colors"],crop=(0,0,.5,.5)).source_frame==view
    selected=load_context(str(p),composite_alpha=True,frame_index=1)
    assert selected.visual_pil.getpixel((0,0))==(255,0,0)
    later=extract(str(p),modules=["colors"],frame_index=1)
    assert later.source_frame["animation_frame_index"]==0
    assert later.source_frame["duration_ms"]==100
    cropped=_extract_from_source(str(p),modules=["colors"],crop=(0,0,.5,.5),frame_index=1)
    assert cropped.source_frame==later.source_frame


@pytest.mark.parametrize("fmt",["gif","png","webp","tiff"])
def test_ordinary_stills_unchanged_and_later_index_fails(tmp_path,fmt):
    p=tmp_path/f"still.{fmt}";Image.new("RGB",(48,48),"red").save(p)
    d=extract(str(p),modules=["stats"])
    assert d.source_frame is None and "source_frame" not in d.to_json()
    with pytest.raises(ValueError):extract(str(p),modules=["stats"],frame_index=1)


@pytest.mark.parametrize("index",[True,-1,32,1.0,None])
def test_frame_index_validates_before_source_io(index):
    with pytest.raises(SelectionError,match="frame_index"):
        extract("/no/such/image",frame_index=index)
    with pytest.raises(SelectionError,match="frame_index"):
        _extract_from_source("/no/such/image",frame_index=index)


def test_caps_and_out_of_range_are_explicit(tmp_path,monkeypatch):
    p=tmp_path/"small.gif";_frames(p)
    with pytest.raises(ValueError,match="outside the available sequence"):
        extract(str(p),modules=["stats"],frame_index=7)
    monkeypatch.setattr(animation,"MAX_FRAME_WORK_PIXELS",240*240)
    with pytest.raises(ValueError,match="canvas pixel cap"):
        extract(str(p),modules=["stats"],frame_index=1)
    monkeypatch.setattr(animation,"MAX_SELECTED_SOURCE_BYTES",p.stat().st_size-1)
    with pytest.raises(ValueError,match="bytes"):
        extract(str(p),modules=["stats"],frame_index=1)
    assert extract(str(p),modules=["stats"]).source_frame["decoder_frame_index"]==0


def test_gif_probe_bounded_no_unbounded_frame_enumeration(tmp_path,monkeypatch):
    p=tmp_path/"animated.gif";_frames(p)
    # No default or selected GIF extraction should call n_frames.
    def fail(_self):
        raise AssertionError("unbounded GIF n_frames enumeration")
    monkeypatch.setattr(GifImagePlugin.GifImageFile,"n_frames",property(fail))
    d=extract(str(p),modules=["stats"]);assert d.source_frame["animation_status"]=="animated"
    d=extract(str(p),modules=["stats"],frame_index=2);assert d.source_frame["decoder_frame_index"]==2
    monkeypatch.setattr(animation,"MAX_GIF_PROBE_BYTES",13)
    d=extract(str(p),modules=["stats"]);assert d.source_frame["animation_status"]=="unknown"
    assert "animation status unknown" in d.to_text()
    still=tmp_path/"normal.png";Image.new("RGB",(240,240),"red").save(still)
    assert find_occurrences(p,still)["reason"]=="animation_status_unknown"
    assert measure_viewport_overlap(still,p)["reason"]=="animation_status_unknown"


def test_gif_truncated_probe_unknown_without_inventing_single_frame(tmp_path):
    p=tmp_path/"still.gif";Image.new("RGB",(48,48),"blue").save(p)
    raw=p.read_bytes()
    assert animation._gif_header_status(raw)=="still"
    assert animation._gif_header_status(raw[:-1])=="unknown"
    p.write_bytes(raw[:-1])
    try:
        d=extract(str(p),modules=["stats"])
    except OSError:
        return  # decoder rejected truncated GIF, also safe
    assert d.source_frame["animation_status"]=="unknown"


def test_legacy_pairwise_first_frame_notice_and_still_scope(tmp_path):
    p=tmp_path/"animated.gif";f=_frames(p)
    still=tmp_path/"normal.png";f[0].save(still)
    loc=locate_image(p,still)
    assert loc["query_source_frame"]["decoder_frame_index"]==0
    from blindsight.image_relation import render_location
    from blindsight.image_changes import render_changes
    assert "only this decoded frame was analyzed" in render_location(loc)
    changes=compare_images(still,p)
    assert changes["location"]["reference_source_frame"]["decoder_frame_index"]==0
    assert "only this decoded frame was analyzed" in render_changes(changes)
    assert "query_source_frame" not in locate_image(still,still)
    assert find_occurrences(p,still)["reason"]=="animated_image"
    assert measure_viewport_overlap(still,p)["reason"]=="animated_image"


def test_webp_partial_alpha_and_actual_cli_mcp_inline_frame(tmp_path):
    p=tmp_path/"alpha.webp"
    first=np.zeros((80,96,4),dtype=np.uint8);first[:]=(255,0,0,0)
    later=first.copy();later[:40,:40]=(0,0,255,128);later[40:,40:]=(0,255,0,255)
    Image.fromarray(first).save(p,save_all=True,append_images=[Image.fromarray(later)],duration=[50,200],loop=1,lossless=True,exact=True)
    d=extract(str(p),modules=["stats","colors"],frame_index=1)
    assert d.image_view["alpha_partial_pixels"]==1600
    assert d.image_view["alpha_opaque_pixels"]==2240
    ctx=load_context(str(p),composite_alpha=True,frame_index=1)
    assert ctx.visual_pil.getpixel((0,0))==(127,127,255)
    cli=subprocess.run([sys.executable,"-m","blindsight",str(p),"-m","stats,colors","-f","json","--frame-index","1"],capture_output=True,text=True,check=True)
    assert json.loads(cli.stdout)==d.to_json()
    inline="data:image/webp;base64,"+base64.b64encode(p.read_bytes()).decode("ascii")
    def call(name,source,**extra):
        req=dict(jsonrpc="2.0",id=1,method="tools/call",params=dict(name=name,arguments=dict(source=source,**extra)))
        c=subprocess.run([sys.executable,"-m","blindsight.mcp_server"],input=json.dumps(req)+"\n",text=True,capture_output=True,check=True)
        rr=json.loads(c.stdout)["result"];assert not rr["isError"],rr
        return rr["content"][0]["text"]
    assert json.loads(call("describe_image",str(p),frame_index=1,modules=["stats","colors"],format="json"))==d.to_json()
    crop=json.loads(call("inspect_region",inline,frame_index=1,x0=0,y0=0,x1=.25,y1=.25,modules=["colors"],format="json"))
    assert crop["source_frame"]==d.source_frame
    assert crop["image_view"]["alpha_partial_pixels"]==24*20
    text=call("read_text",str(p),frame_index=1,include_positions=True)
    assert "source frame: WebP decoder index 1" in text and "transparency composited on white" in text
