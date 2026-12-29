"""Real TIFF/embedded EXIF entries a decoder can silently discard."""
from __future__ import annotations

from io import BytesIO
import json
import struct
import subprocess
import sys

import numpy as np
from PIL import Image, UnidentifiedImageError
import pytest

from blindsight import extract
from blindsight.context import load_context
from blindsight.mcp_server import _extract_from_source


def pack(endian, fmt, *values):
    return struct.pack(endian + fmt, *values)


def entry(endian, tag, kind, count, data):
    if isinstance(data, int):
        data = pack(endian, "I", data)
    assert len(data) == 4
    return pack(endian, "HHI", tag, kind, count) + data


def short_value(endian, value):
    return pack(endian, "H", value) + b"\0\0"


def orientation_entries(endian, tags):
    return [entry(endian, 274, kind, count, short_value(endian, code))
            for kind, count, code in tags]


def ifd0(endian, tags):
    return (b"II" if endian == "<" else b"MM") + pack(endian, "HIH", 42, 8, len(tags)) + b"".join(tags) + pack(endian, "I", 0)


def raw_tiff(tmp_path, endian, orientation):
    """Single-strip RGB classic TIFF, exact encoded pixels without Pillow writer normalization."""
    w, h = 16, 8
    a = np.zeros((h, w, 3), dtype=np.uint8)
    a[:4, :7] = (10, 20, 30)
    a[4:, 7:] = (30, 100, 210)
    tags = [
        entry(endian, 256, 4, 1, w), entry(endian, 257, 4, 1, h),
        None, entry(endian, 259, 3, 1, short_value(endian, 1)),
        entry(endian, 262, 3, 1, short_value(endian, 2)), None,
        *orientation_entries(endian, orientation),
        entry(endian, 277, 3, 1, short_value(endian, 3)),
        entry(endian, 278, 4, 1, h), entry(endian, 279, 4, 1, a.nbytes),
        entry(endian, 284, 3, 1, short_value(endian, 1)),
    ]
    offset = 8 + 2 + len(tags)*12 + 4
    tags[2] = entry(endian, 258, 3, 3, offset)
    tags[5] = entry(endian, 273, 4, 1, offset+6)
    p=tmp_path/"raw.tiff"
    p.write_bytes(ifd0(endian, tags) + pack(endian, "3H", 8, 8, 8) + a.tobytes())
    return p, a


def embedded(tmp_path, fmt, endian, orientation):
    p=tmp_path/("embedded."+fmt.lower())
    raw=ifd0(endian, orientation_entries(endian, orientation))
    Image.new("RGB", (32, 20), "red").save(p, format=fmt, exif=b"Exif\0\0"+raw)
    return p


BAD_ORIENTATIONS = [
    [(3, 0, 6)],       # peer reproducer: zero count
    [(99, 1, 6)],      # peer reproducer: unknown field type
    [(4, 1, 6)],       # LONG not SHORT
    [(3, 2, 6)],       # two samples not one
    [(3, 1, 6), (3, 1, 6)],  # identical duplicate is still ambiguous structure
    [(3, 1, 6), (3, 1, 8)],  # conflicting duplicate
]


@pytest.mark.parametrize("endian", ["<", ">"])
@pytest.mark.parametrize("orientation", BAD_ORIENTATIONS)
def test_malformed_classic_tiff_tag_not_identity(tmp_path,endian,orientation):
    p,_=raw_tiff(tmp_path,endian,orientation)
    # Check actual file-backed decoder can open its valid raster, not a mock.
    with Image.open(p) as im:
        assert im.format=="TIFF"
    for call in (
        lambda:extract(str(p),modules=["stats"],coordinate_frame="display"),
        lambda:_extract_from_source(str(p),modules=["stats"],crop=(0,0,1,1),coordinate_frame="display"),
    ):
        with pytest.raises(ValueError,match="cannot read source EXIF orientation"):
            call()


@pytest.mark.parametrize("endian", ["<", ">"])
@pytest.mark.parametrize("code", [None,1,6,8])
def test_classic_tiff_valid_or_absent_matches_known_pixels(tmp_path,endian,code,retained_tiff_tag):
    p,raw=raw_tiff(tmp_path,endian,[] if code is None else [(3,1,code)])
    expected={None:raw,1:raw,6:np.rot90(raw,-1),8:np.rot90(raw,1)}[code]
    if retained_tiff_tag(p, code, expected):
        return
    ctx=load_context(str(p),composite_alpha=True,coordinate_frame="display")
    np.testing.assert_array_equal(np.asarray(ctx.visual_pil),expected)
    assert ctx.source_orientation["code"]==code
    assert ctx.source_orientation["applied_by"]==("none" if code in (None,1) else "tiff-decoder")
    crop=_extract_from_source(str(p),modules=["stats"],crop=(0,0,1,.5),coordinate_frame="display")
    assert crop.region["box_pixels"]==[0,0,expected.shape[1],round(expected.shape[0]/2)]
    assert crop.source_orientation==ctx.source_orientation


@pytest.mark.parametrize("fmt",["JPEG","PNG"])
@pytest.mark.parametrize("endian", ["<", ">"])
@pytest.mark.parametrize("orientation",BAD_ORIENTATIONS)
def test_embedded_malformed_tag_not_identity(tmp_path,fmt,endian,orientation):
    p=embedded(tmp_path,fmt,endian,orientation)
    with pytest.raises(ValueError,match="cannot read source EXIF orientation"):
        extract(str(p),modules=["stats"],coordinate_frame="display")
    with pytest.raises(ValueError,match="cannot read source EXIF orientation"):
        _extract_from_source(str(p),modules=["stats"],crop=(0,0,1,1),coordinate_frame="display")


@pytest.mark.parametrize("fmt",["JPEG","PNG"])
@pytest.mark.parametrize("endian", ["<", ">"])
@pytest.mark.parametrize("code",[None,1,6])
def test_embedded_valid_or_absent(tmp_path,fmt,endian,code):
    p=embedded(tmp_path,fmt,endian,[] if code is None else [(3,1,code)])
    d=extract(str(p),modules=["stats"],coordinate_frame="display")
    assert d.source_orientation["code"]==code
    assert (d.width,d.height)==((20,32) if code==6 else (32,20))


@pytest.mark.parametrize("raw",[
    b"II"+struct.pack("<HI",42,0),            # no IFD0
    b"II"+struct.pack("<HI",42,0xfffffff0),   # offset outside
    b"MM"+struct.pack(">HIH",42,8,65535),     # claimed table outside
    b"II"+struct.pack("<HIH",42,8,0),        # missing next pointer
    b"II"+struct.pack("<HI",43,8),            # BigTIFF magic
])
def test_bounded_reader_truncated_and_out_of_bounds(raw):
    from blindsight.context import _read_ifd0_orientation
    stream=BytesIO(raw);stream.seek(3)
    with pytest.raises(ValueError):_read_ifd0_orientation(stream)
    assert stream.tell()==3


@pytest.mark.parametrize("fmt",["JPEG","PNG"])
def test_embedded_out_of_bounds_actual_source(tmp_path,fmt):
    p=tmp_path/("offset."+fmt.lower())
    Image.new("RGB",(32,20),"red").save(p,format=fmt,exif=b"Exif\0\0II"+pack("<","HI",42,0xfffffff0))
    with pytest.raises(ValueError,match="cannot read source EXIF orientation"):
        extract(str(p),modules=["stats"],coordinate_frame="display")
    with pytest.raises(ValueError,match="cannot read source EXIF orientation"):
        _extract_from_source(str(p),modules=["stats"],crop=(0,0,1,1),coordinate_frame="display")


def test_big_tiff_explicit_display_refusal(tmp_path):
    # Actual single-page BigTIFF bytes, not merely a header. Native remains a
    # decoder-dependent contract; display refuses if the decoder can open it.
    tags=[(256,4,1,16),(257,4,1,8),(258,3,3,pack("<","3H",8,8,8)+b"\0\0"),
          (259,3,1,1),(262,3,1,2),(273,16,1,0),(274,3,1,6),
          (277,3,1,3),(278,4,1,8),(279,16,1,384),(284,3,1,1)]
    offset=16+8+len(tags)*20+8
    tags[5]=(273,16,1,offset)
    raw=b"II"+pack("<","HHHQ",43,8,0,16)+pack("<","Q",len(tags))
    for tag,kind,count,value in tags:
        raw+=pack("<","HHQ",tag,kind,count)+(pack("<","Q",value) if isinstance(value,int) else value)
    raw+=pack("<","Q",0)+bytes([10,20,30])*128
    p=tmp_path/"big.tiff";p.write_bytes(raw)
    with pytest.raises((ValueError,UnidentifiedImageError)):
        extract(str(p),modules=["stats"],coordinate_frame="display")
    try:
        with Image.open(p) as im:im.load()
    except (UnidentifiedImageError,OSError):
        return
    with pytest.raises(ValueError,match="not BigTIFF"):
        extract(str(p),modules=["stats"],coordinate_frame="display")
    with pytest.raises(ValueError,match="not BigTIFF"):
        _extract_from_source(str(p),modules=["stats"],crop=(0,0,1,1),coordinate_frame="display")


@pytest.mark.parametrize("malformed",[[(3,0,6)],[(99,1,6)],[(3,1,6),(3,1,8)]])
def test_actual_installed_cli_and_mcp_both_refuse(tmp_path,malformed):
    p,_=raw_tiff(tmp_path,"<",malformed)
    c=subprocess.run([sys.executable,"-m","blindsight",str(p),"-m","stats","--coordinate-frame","display"],capture_output=True,text=True)
    assert c.returncode==1 and "cannot read source EXIF orientation" in c.stderr
    def call(name,args):
        req=dict(jsonrpc="2.0",id=1,method="tools/call",params=dict(name=name,arguments=dict(source=str(p),coordinate_frame="display",**args)))
        m=subprocess.run([sys.executable,"-m","blindsight.mcp_server"],input=json.dumps(req)+"\n",capture_output=True,text=True,check=True)
        return json.loads(m.stdout)["result"]
    for name,args in [("describe_image",{"modules":["stats"]}),("inspect_region",dict(x0=0,y0=0,x1=1,y1=1,modules=["stats"])),("read_text",{})]:
        r=call(name,args)
        assert r["isError"] and "cannot read source EXIF orientation" in r["content"][0]["text"]


def test_valid_classic_compressed_tiff_display(tmp_path,retained_tiff_tag):
    data=np.zeros((24,40,3),np.uint8);data[:12,:18]=(120,10,240)
    e=Image.Exif();e[274]=6
    p=tmp_path/"compressed.tiff";Image.fromarray(data).save(p,exif=e,compression="tiff_lzw")
    if retained_tiff_tag(p, 6, np.rot90(data, -1)):
        return
    ctx=load_context(str(p),composite_alpha=True,coordinate_frame="display")
    np.testing.assert_array_equal(np.asarray(ctx.visual_pil),np.rot90(data,-1))
    assert ctx.source_orientation["applied_by"]=="tiff-decoder"


@pytest.mark.parametrize("damage",["offset","table"])
def test_actual_tiff_out_of_bounds_ifd0(tmp_path,damage):
    p,_=raw_tiff(tmp_path,"<",[(3,1,6)])
    raw=bytearray(p.read_bytes())
    if damage=="offset":
        raw[4:8]=pack("<","I",0xfffffff0)
    else:
        raw[8:10]=pack("<","H",65535)
    p.write_bytes(raw)
    # Pillow may refuse the malformed directory before BlindSight can examine
    # it. It must not produce a display-coordinate descriptor either way.
    for call in (
        lambda:extract(str(p),modules=["stats"],coordinate_frame="display"),
        lambda:_extract_from_source(str(p),modules=["stats"],crop=(0,0,1,1),coordinate_frame="display"),
    ):
        with pytest.raises((ValueError,OSError)):
            call()


@pytest.mark.parametrize("fmt", ["JPEG", "PNG", "TIFF"])
def test_typed_exif_diagnostic_native_retry_scope(tmp_path, fmt):
    from blindsight import DisplayCoordinateError
    if fmt == "TIFF":
        p, _ = raw_tiff(tmp_path, "<", [(3, 1, 6), (3, 1, 8)])
    else:
        p = embedded(tmp_path, fmt, "<", [(3, 1, 6), (3, 1, 8)])
    for opts in ({}, {"crop": (0, 0, 1, 1)}):
        with pytest.raises(DisplayCoordinateError) as error:
            extract(p, modules=["stats"], coordinate_frame="display", **opts)
        assert error.value.reason == "exif_orientation_unverified"
        assert error.value.native_retry is (fmt != "TIFF")
        assert ("decoder-native pixels" in str(error.value)) is (fmt != "TIFF")
