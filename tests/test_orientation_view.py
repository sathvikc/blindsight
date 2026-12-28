"""Actual encoded formats and independently transformed orientation/crop truth."""
import base64
import json
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw
import pytest

from blindsight import extract, locate_image, compare_images, find_occurrences, measure_viewport_overlap
from blindsight.context import load_context
from blindsight.mcp_server import _extract_from_source


def _transform(a, code):
    return {1: lambda: a, 2: lambda: a[:, ::-1], 3: lambda: a[::-1, ::-1], 4: lambda: a[::-1],
            5: lambda: a.transpose(1, 0, 2), 6: lambda: np.rot90(a, -1),
            7: lambda: a.transpose(1, 0, 2)[::-1, ::-1], 8: lambda: np.rot90(a, 1)}[code]()


def _source(tmp_path, fmt, code, *, compression=None, square=False):
    h = 64 if square else 48
    a = np.zeros((h, 64, 3 if fmt != "PNG" else 4), np.uint8)
    a[:, :, :3] = (9, 20, 31)
    a[:20, :20, :3] = (255, 0, 0)
    a[-10:, -20:, :3] = (0, 0, 255)
    a[12:34, 29:50, :3] = (0, 255, 0)
    if fmt == "PNG":
        a[:, :, 3] = 255
        a[0:12, 0:15, 3] = 0
        a[20:30, 25:40, 3] = 128
    exif = Image.Exif()
    if code is not None:
        exif[274] = code
    exif[271] = "Synthetic camera"
    path = tmp_path / {"JPEG":"source.jpg", "PNG":"source.png", "TIFF":"source.tiff"}[fmt]
    opts = {"exif": exif}
    if fmt == "JPEG":
        opts["quality"] = 95
    if compression:
        opts["compression"] = compression
    Image.fromarray(a).save(path, format=fmt, **opts)
    if fmt == "JPEG":
        with Image.open(path) as im:
            encoded = np.array(im.convert("RGB"))
    elif fmt == "PNG":
        q = a.astype(np.uint32)
        alpha = q[:,:,3:4]
        encoded = ((q[:,:,:3]*alpha+255*(255-alpha)+127)//255).astype(np.uint8)
    else:
        encoded = a
    return path,encoded


@pytest.mark.parametrize("fmt", ["JPEG", "PNG", "TIFF"])
@pytest.mark.parametrize("code",range(1,9))
def test_all_eight_orientation_metadata_frames_and_crop(tmp_path, fmt, code, retained_tiff_tag):
    p,stored = _source(tmp_path,fmt,code)
    display = _transform(stored,code)
    if retained_tiff_tag(p, code, display):
        return
    applied = fmt=="TIFF" and code!=1
    expected = display if applied else stored
    ctx = load_context(str(p), composite_alpha=True)
    np.testing.assert_array_equal(np.asarray(ctx.visual_pil.convert("RGB")), expected)
    d = extract(str(p),modules=["stats","colors","exif"])
    view=d.source_orientation
    assert view["code"]==code and view["valid"] is True
    assert view["encoded_size"]==list(stored.shape[:2][::-1])
    assert view["display_size"]==list(display.shape[:2][::-1])
    assert view["decoded_size"]==list(expected.shape[:2][::-1])
    assert view["exif_applied"] is applied
    assert view["coordinate_frame"]==("display-image-normalized" if applied else "encoded-image-normalized")
    assert d.to_json()["source_orientation"]==view
    assert (d.width,d.height)==tuple(expected.shape[:2][::-1])
    assert d.get("exif").data["orientation"]==("portrait" if display.shape[0]>display.shape[1] else "landscape")
    assert "source orientation:" in d.to_text()
    reduced=extract(str(p),modules=["colors"])
    assert reduced.source_orientation==view and "source orientation:" in reduced.to_text(max_chars=900)
    crop=_extract_from_source(str(p),modules=["stats","colors","exif"],crop=(.1,.2,.6,.8))
    w,h=expected.shape[:2][::-1];box=[round(.1*w),round(.2*h),round(.6*w),round(.8*h)]
    assert crop.region=={"original_width":w,"original_height":h,"box_pixels":box,
                        "coordinate_frame":"crop-local-display" if applied else "crop-local-encoded",
                        "exif_applied":applied}
    assert crop.source_orientation==view and crop.get("exif").data["present"] is False
    ref=tmp_path/"crop.png";Image.fromarray(expected[box[1]:box[3],box[0]:box[2]]).save(ref)
    actual=crop.to_json()["modules"];independent=extract(str(ref),modules=["stats","colors"]).to_json()["modules"]
    assert {k:actual[k] for k in independent}==independent


@pytest.mark.parametrize("code",[2,3,4,5,6,7,8])
def test_compressed_tiff_decoder_orientation_matches_known_pixels(tmp_path,code,retained_tiff_tag):
    p,a=_source(tmp_path,"TIFF",code,compression="tiff_lzw")
    if retained_tiff_tag(p, code, _transform(a,code)):
        return
    ctx=load_context(str(p),composite_alpha=True)
    np.testing.assert_array_equal(np.asarray(ctx.visual_pil.convert("RGB")),_transform(a,code))
    assert ctx.source_orientation["encoded_size"]==[64,48]
    assert ctx.source_orientation["exif_applied"]


@pytest.mark.parametrize("code",[None,0,9])
def test_missing_and_invalid_orientation_never_invents_display(tmp_path,code):
    p,_=_source(tmp_path,"PNG",code)
    result=extract(str(p),modules=["stats","exif"])
    assert result.get("exif").data["orientation"] is None
    if code is None:
        assert result.source_orientation is None
        assert "source_orientation" not in result.to_json()
    else:
        assert result.source_orientation["code"]==code
        assert result.source_orientation["valid"] is False
        assert result.source_orientation["display_size"] is None
        assert "display orientation unknown" in result.to_text()


def test_square_orientation_and_ordinary_tiff_not_refused(tmp_path):
    p,_=_source(tmp_path,"TIFF",1,square=True)
    assert extract(str(p),modules=["exif"]).get("exif").data["orientation"]=="square"
    # Existing pairwise APIs are still callable on ordinary TIFF, even if
    # raster content/size does not satisfy a matching algorithm's thresholds.
    for operation in (locate_image,compare_images,find_occurrences,measure_viewport_overlap):
        assert "status" in operation(p,p)


@pytest.mark.parametrize("code",[2,6])
def test_pairwise_refuses_decoder_transformed_tiff_on_either_side(tmp_path,code):
    p,a=_source(tmp_path,"TIFF",code)
    normal=tmp_path/"normal.png";Image.fromarray(a).save(normal)
    for operation in (locate_image,compare_images,find_occurrences,measure_viewport_overlap):
        for first,second in ((p,normal),(normal,p)):
            with pytest.raises(ValueError,match="nonidentity TIFF orientation"):
                operation(first,second)
    assert load_context(str(normal)).source_orientation is None


def test_actual_cli_mcp_read_and_inline_crop_orientation_contract(tmp_path, retained_tiff_tag):
    p,stored=_source(tmp_path,"TIFF",6)
    refused=retained_tiff_tag(p,6,_transform(stored,6))
    reason="cannot verify decoder-applied TIFF orientation coordinate frame"
    cli=subprocess.run([sys.executable,"-m","blindsight",str(p),"-m","stats,colors","-f","json"],capture_output=True,text=True)
    if refused:
        assert cli.returncode == 1 and not cli.stdout
        assert reason in cli.stderr and "Traceback" not in cli.stderr
    else:
        assert cli.returncode == 0
        api=extract(str(p),modules=["stats","colors"]).to_json()
        assert json.loads(cli.stdout)==api
    def call(name,source,**extra):
        req=dict(jsonrpc="2.0",id=1,method="tools/call",params=dict(name=name,arguments=dict(source=source,**extra)))
        c=subprocess.run([sys.executable,"-m","blindsight.mcp_server"],input=json.dumps(req)+"\n",capture_output=True,text=True,check=True)
        result=json.loads(c.stdout)["result"]
        assert result["isError"] is refused
        if refused:
            assert reason in result["content"][0]["text"] and "structuredContent" not in result
        return result["content"][0]["text"]
    description=call("describe_image",str(p),modules=["stats","colors"],format="json")
    inline="data:image/tiff;base64,"+base64.b64encode(p.read_bytes()).decode("ascii")
    crop_reply=call("inspect_region",inline,x0=0,y0=0,x1=.5,y1=.5,modules=["colors"],format="json")
    text=call("read_text",str(p),include_positions=True)
    if refused:
        return
    assert json.loads(description)==api
    crop=json.loads(crop_reply)
    assert crop["region"]["coordinate_frame"]=="crop-local-display"
    assert crop["source_orientation"]==api["source_orientation"]
    assert "source orientation:" in text
