"""Display is explicit; the native decoder and pairwise contract stay intact."""
from __future__ import annotations

import base64
import json
import subprocess
import sys

import numpy as np
from PIL import Image
import pytest

from blindsight import extract
from blindsight.context import load_context
from blindsight.extractor import SelectionError
from blindsight.mcp_server import _extract_from_source


def transform(a, code):
    return [None, lambda:a, lambda:a[:,::-1], lambda:a[::-1,::-1], lambda:a[::-1],
            lambda:a.transpose(1,0,2), lambda:np.rot90(a,-1),
            lambda:a.transpose(1,0,2)[::-1,::-1], lambda:np.rot90(a,1)][code]()


def source(tmp_path, fmt, code):
    a=np.zeros((42,64,3 if fmt!="PNG" else 4),np.uint8)
    a[:,:,:3]=(20,40,80);a[:10,:21,:3]=(255,0,0);a[20:40,38:60,:3]=(5,240,83)
    if fmt=="PNG":
        a[:,:,3]=255;a[:8,:14,3]=0;a[14:23,27:40,3]=128
    e=Image.Exif()
    if code is not None:e[274]=code
    e[271]="Test camera"
    p=tmp_path/(fmt.lower()+'.'+{"JPEG":"jpg","PNG":"png","TIFF":"tiff"}[fmt])
    Image.fromarray(a).save(p,format=fmt,exif=e)
    if fmt=="JPEG":
        with Image.open(p) as im: a=np.array(im.convert("RGB"))
    elif fmt=="PNG":
        q=a.astype(np.uint32);alpha=q[:,:,3:4]
        a=((q[:,:,:3]*alpha+255*(255-alpha)+127)//255).astype(np.uint8)
    return p,a


@pytest.mark.parametrize("fmt",["JPEG","PNG","TIFF"])
@pytest.mark.parametrize("code",range(1,9))
def test_all_display_transforms_and_actual_crop(tmp_path,fmt,code,retained_tiff_tag):
    p,raw=source(tmp_path,fmt,code);ref=transform(raw,code)
    if retained_tiff_tag(p, code, ref):
        return
    native=load_context(str(p),composite_alpha=True)
    ctx=load_context(str(p),composite_alpha=True,coordinate_frame="display")
    np.testing.assert_array_equal(np.asarray(ctx.visual_pil),ref)
    np.testing.assert_array_equal(np.asarray(ctx.pil.convert("RGB")), np.asarray(native.pil.convert("RGB")))
    assert ctx.visual_pil.format is None
    assert ctx.visual_pil.getexif().get(274) is None
    assert not ctx.visual_pil.info
    d=extract(str(p),modules=["stats","colors","exif"],coordinate_frame="display")
    w,h=ref.shape[:2][::-1]
    assert (d.width,d.height)==(w,h)
    assert d.source_orientation["decoded_size"]==[native.width,native.height]
    assert d.source_orientation["analyzed_size"]==[w,h]
    assert d.source_orientation["applied_by"]==("none" if code==1 else "tiff-decoder" if fmt=="TIFF" else "blindsight")
    assert d.source_orientation["coordinate_frame"]=="display-image-normalized"
    assert d.source_orientation["exif_applied"] is (code!=1)
    assert d.get("exif").data["device"]=="Test camera"
    assert ctx.image_view==native.image_view
    crop=_extract_from_source(str(p),modules=["stats","colors","exif"],crop=(.1,.2,.6,.8),coordinate_frame="display")
    box=[round(.1*w),round(.2*h),round(.6*w),round(.8*h)]
    assert crop.region["box_pixels"]==box and crop.region["coordinate_frame"]=="crop-local-display"
    assert crop.source_orientation==d.source_orientation
    assert crop.get("exif").data["present"] is False
    expected=tmp_path/"expected.png";Image.fromarray(ref[box[1]:box[3],box[0]:box[2]]).save(expected)
    want=extract(str(expected),modules=["stats","colors"]).to_json()["modules"]
    actual=crop.to_json()["modules"]
    assert {k:actual[k] for k in want}==want


@pytest.mark.parametrize("bad",[True,0,None,"encoded",[],{}])
def test_invalid_choice_before_source_resolution(bad):
    with pytest.raises(SelectionError,match="coordinate_frame"):
        extract("/no/file",coordinate_frame=bad)
    with pytest.raises(SelectionError,match="coordinate_frame"):
        _extract_from_source("/no/file",coordinate_frame=bad)


def test_absent_and_invalid_tag(tmp_path):
    p=tmp_path/"no-tag.png";Image.new("RGB",(32,20),"red").save(p)
    d=extract(str(p),modules=["stats","exif"],coordinate_frame="display")
    assert d.source_orientation["code"] is None and d.source_orientation["valid"] is None
    assert d.source_orientation["applied_by"]=="none" and d.get("exif").data=={"present":False}
    assert "decoder reported no EXIF orientation" in d.to_text()
    assert extract(str(p),modules=["stats"]).source_orientation is None
    for code in (0,9):
        p,_=source(tmp_path,"PNG",code)
        with pytest.raises(ValueError,match="invalid EXIF orientation"):
            extract(str(p),coordinate_frame="display")
        with pytest.raises(ValueError,match="invalid EXIF orientation"):
            _extract_from_source(str(p),crop=(0,0,1,1),coordinate_frame="display")


@pytest.mark.parametrize("fmt",["GIF","WEBP","PNG","TIFF"])
def test_animation_and_multipage_refusal(tmp_path,fmt):
    p=tmp_path/f"sequence.{fmt.lower()}"
    a=Image.new("RGB",(40,30),"red");b=Image.new("RGB",(40,30),"blue")
    a.save(p,format=fmt,save_all=True,append_images=[b],duration=100)
    with pytest.raises(ValueError,match="display coordinates"):
        extract(str(p),coordinate_frame="display")
    with pytest.raises(ValueError,match="display coordinates"):
        _extract_from_source(str(p),crop=(0,0,1,1),coordinate_frame="display")
    with pytest.raises(SelectionError,match="later frame"):
        extract("/no/file",frame_index=1,coordinate_frame="display")


def test_cli_and_real_mcp_stdio(tmp_path):
    p,_=source(tmp_path,"PNG",6)
    api=extract(str(p),modules=["stats","colors"],coordinate_frame="display").to_json()
    cli=subprocess.run([sys.executable,"-m","blindsight",str(p),"-m","stats,colors","-f","json","--coordinate-frame","display"],capture_output=True,text=True,check=True)
    assert json.loads(cli.stdout)==api
    for option in ("--locate-in","--compare-to","--find-occurrences-in","--overlap-with"):
        bad=subprocess.run([sys.executable,"-m","blindsight",str(p),option,str(p),"--coordinate-frame","display"],capture_output=True,text=True)
        assert bad.returncode==2 and "does not accept extraction options" in bad.stderr
    def call(name,src,**args):
        req={"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":name,"arguments":{"source":src,**args}}}
        c=subprocess.run([sys.executable,"-m","blindsight.mcp_server"],input=json.dumps(req)+"\n",capture_output=True,text=True,check=True)
        r=json.loads(c.stdout)["result"];assert not r["isError"],r
        return r["content"][0]["text"]
    assert json.loads(call("describe_image",str(p),modules=["stats","colors"],format="json",coordinate_frame="display"))==api
    inline="data:image/png;base64,"+base64.b64encode(p.read_bytes()).decode()
    crop=json.loads(call("inspect_region",inline,x0=0,y0=0,x1=.5,y1=.5,format="json",modules=["colors"],coordinate_frame="display"))
    assert crop["region"]["coordinate_frame"]=="crop-local-display"
    assert crop["source_orientation"]==api["source_orientation"]
    read=call("read_text",str(p),include_positions=True,coordinate_frame="display")
    assert "applied by Blindsight" in read and "transparency composited on white" in read

def test_pairwise_mcp_does_not_silently_ignore_display():
    from blindsight import mcp_server
    for name in ("locate_image", "compare_images", "find_occurrences", "measure_viewport_overlap"):
        request={"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":name,"arguments":{"coordinate_frame":"display"}}}
        reply=mcp_server.handle_message(request)["result"]
        assert reply["isError"] and "do not accept display coordinates" in reply["content"][0]["text"]


def test_decoder_cap_and_unsupported_still_formats(tmp_path, monkeypatch):
    p=tmp_path/"large.png";Image.new("RGB",(48,48),"white").save(p)
    monkeypatch.setattr(Image,"MAX_IMAGE_PIXELS",2048)
    with pytest.raises(ValueError,match="image exceeds"):
        extract(str(p),modules=["stats"],coordinate_frame="display")
    monkeypatch.setattr(Image,"MAX_IMAGE_PIXELS",None)
    for fmt in ("BMP","GIF","WEBP"):
        q=tmp_path/("still."+fmt.lower());Image.new("RGB",(32,24),"white").save(q,format=fmt)
        with pytest.raises(ValueError,match="display coordinates"):
            extract(str(q),modules=["stats"],coordinate_frame="display")


def test_no_tag_with_other_exif_stays_metadata_source(tmp_path):
    p,_=source(tmp_path,"JPEG",None)
    d=extract(str(p),modules=["exif"],coordinate_frame="display")
    native=extract(str(p),modules=["exif"])
    assert d.get("exif").data==native.get("exif").data
    assert d.source_orientation["code"] is None
    assert d.source_orientation["analyzed_size"]==[64,42]


@pytest.mark.parametrize("fmt",["JPEG","PNG"])
def test_corrupt_cached_exif_is_not_absent_tag(tmp_path,fmt):
    # A valid raster with a truncated IFD count. Pillow may parse and cache
    # an empty EXIF object on open/load, before the strict tag lookup.
    p=tmp_path/("bad."+fmt.lower())
    Image.new("RGB",(32,24),"red").save(p,format=fmt,
        exif=b"Exif\0\0II*\0\x08\0\0\0\xff")
    with pytest.raises(ValueError,match="cannot read source EXIF orientation"):
        extract(str(p),modules=["stats"],coordinate_frame="display")
    with pytest.raises(ValueError,match="cannot read source EXIF orientation"):
        _extract_from_source(str(p),modules=["stats"],crop=(0,0,1,1),coordinate_frame="display")


def test_invalid_orientation_has_typed_reason(tmp_path):
    from blindsight import DisplayCoordinateError
    p, _ = source(tmp_path, "PNG", 9)
    for crop in ({}, {"crop": (0, 0, 1, 1)}):
        with pytest.raises(DisplayCoordinateError) as error:
            extract(p, modules=["stats"], coordinate_frame="display", **crop)
        assert error.value.reason == "invalid_exif_orientation" and error.value.native_retry
        assert "[display_coordinates:invalid_exif_orientation]" in str(error.value)
