"""Explicit color management preserves defaults, alpha and crop geometry."""
from __future__ import annotations

from io import BytesIO
import json
import struct
import zlib

import jsonschema
import numpy as np
import pytest
from PIL import Image, PngImagePlugin, features

from blindsight import extract
from blindsight import color_management as cm
from blindsight import context, mcp_server
from blindsight.cli import main
from blindsight.extractor import SelectionError
from blindsight.mcp_schemas import OUTPUT_SCHEMAS


@pytest.fixture
def srgb():
    if not features.check("littlecms2"):
        pytest.skip("Pillow ImageCms is not installed")
    from PIL import ImageCms
    return ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()


def _tags(profile):
    n = struct.unpack_from(">I", profile, 128)[0]
    return {bytes(profile[pos:pos+4]): pos for pos in range(132, 132 + 12*n, 12)}


@pytest.fixture
def swapped(srgb):
    # The standard sRGB matrix with red/green primaries interchanged.
    # White and equal-channel colors are unaffected; no third-party profile.
    b = bytearray(srgb)
    tags = _tags(b)
    for a, c in ((b"rXYZ", b"gXYZ"), (b"rTRC", b"gTRC")):
        i, j = tags[a] + 4, tags[c] + 4
        b[i:i+8], b[j:j+8] = b[j:j+8], b[i:i+8]
    b[84:100] = b"\0"*16
    return bytes(b)


@pytest.fixture
def gray_profile(srgb):
    # Construct a gray matrix profile using the sRGB white point and curve.
    tags = _tags(srgb)
    specs = [(b"desc", b"desc"), (b"cprt", b"cprt"),
             (b"wtpt", b"wtpt"), (b"kTRC", b"rTRC")]
    header = bytearray(srgb[:128])
    header[16:20] = b"GRAY"
    header[84:100] = b"\0"*16
    table = bytearray(struct.pack(">I", len(specs)))
    data = bytearray()
    start = 128 + 4 + len(specs)*12
    for target, original in specs:
        pos = tags[original]
        off, size = struct.unpack_from(">II", srgb, pos+4)
        table += struct.pack(">4sII", target, start+len(data), size)
        data += srgb[off:off+size]
        data += b"\0"*((-len(data))%4)
    result = header + table + data
    struct.pack_into(">I", result, 0, len(result))
    return bytes(result)


def test_literal_swap_and_default(tmp_path, swapped):
    f = tmp_path / "patch.png"
    Image.new("RGB", (32, 24), (153, 0, 0)).save(f, icc_profile=swapped)
    legacy = extract(str(f), modules=["colors"])
    assert legacy.to_json() == extract(str(f), modules=["colors"], color_mode="decoded").to_json()
    assert "color_view" not in legacy.to_json()
    assert legacy.get("colors").data["dominant"][0]["hex"] == "#990000"
    got = extract(str(f), modules=["colors"], color_mode="icc-srgb")
    assert got.get("colors").data["dominant"][0]["hex"] == "#009900"
    assert got.color_view == {"method": "embedded-icc-matrix-to-srgb",
                              "source_color_space": "RGB", "output_color_space": "sRGB",
                              "rendering_intent": "relative-colorimetric",
                              "profile_version_major": swapped[8], "profile_bytes": len(swapped)}
    assert "converted to 8-bit sRGB" in got.to_text()
    jsonschema.validate(got.to_json(), OUTPUT_SCHEMAS["describe_image"])
    ctx = context.load_context(str(f), composite_alpha=True, color_mode="icc-srgb")
    try:
        assert ctx.pil.info["icc_profile"] == swapped
        assert ctx.pil.getpixel((0, 0)) == (153, 0, 0)
        assert ctx.visual_pil.info == {}
        assert ctx.visual_pil.getpixel((0, 0)) == (0, 153, 0)
    finally:
        ctx.pil.close()


@pytest.mark.parametrize("mode", ["RGBA", "P", "RGB"])
def test_alpha_key_palette_and_crop(tmp_path, swapped, mode):
    f = tmp_path / "patch.png"
    if mode == "RGBA":
        im = Image.new("RGBA", (16, 16), (153, 0, 0, 128))
        im.paste((200, 30, 40, 0), (0, 0, 8, 8))
        im.save(f, icc_profile=swapped)
    elif mode == "P":
        im = Image.new("P", (16, 16), 0)
        im.putpalette([153, 0, 0, 200, 30, 40] + [0]*762)
        im.paste(1, (0, 0, 8, 8))
        im.save(f, icc_profile=swapped, bits=8, transparency=bytes([128, 0]))
    else:
        im = Image.new("RGB", (16, 16), (153, 0, 0))
        im.paste((200, 30, 40), (0, 0, 8, 8))
        im.save(f, icc_profile=swapped, transparency=(200, 30, 40))
    ctx = context.load_context(str(f), composite_alpha=True, color_mode="icc-srgb")
    try:
        assert ctx.rgb[0, 0].tolist() == [255, 255, 255]
        expected = [0, 153, 0] if mode == "RGB" else [127, 204, 127]
        assert ctx.rgb[-1, -1].tolist() == expected
        assert ctx.image_view["alpha_zero_pixels"] == 64
        assert ctx.image_view["alpha_partial_pixels"] == (0 if mode == "RGB" else 192)
        crop = mcp_server._extract_from_source(str(f), modules=["colors", "stats"],
                     crop=(.5,.5,1.,1.), color_mode="icc-srgb")
        want = tmp_path / "expected.png"
        ctx.visual_pil.crop((8,8,16,16)).save(want)
        expected_result = extract(str(want), modules=["colors","stats"])
        assert crop.to_json()["modules"] == expected_result.to_json()["modules"]
        assert crop.color_view == ctx.color_view
        assert crop.region["box_pixels"] == [8,8,16,16]
        if mode == "RGB":
            assert crop.image_view is None
        else:
            assert crop.image_view["alpha_partial_pixels"] == 64
        jsonschema.validate(crop.to_json(), OUTPUT_SCHEMAS["inspect_region"])
    finally:
        ctx.pil.close()


def test_gray_alpha(tmp_path, gray_profile):
    f = tmp_path / "gray.png"
    Image.new("LA", (16,16), (128,128)).save(f, icc_profile=gray_profile)
    ctx = context.load_context(str(f), composite_alpha=True, color_mode="icc-srgb")
    try:
        assert ctx.color_view["source_color_space"] == "GRAY"
        assert np.max(np.abs(ctx.rgb.astype(int)-191)) <= 1
        assert ctx.image_view["alpha_partial_pixels"] == 256
    finally:
        ctx.pil.close()


def test_display_orientation_independent_of_color(tmp_path, swapped):
    im = Image.new("RGB", (32,24), (153,0,0))
    im.paste((0,153,0), (0,0,16,12))
    exif = Image.Exif()
    exif[274] = 6
    f = tmp_path / "oriented.jpg"
    im.save(f, icc_profile=swapped, exif=exif, quality=100, subsampling=0)
    native = context.load_context(str(f), composite_alpha=True, color_mode="icc-srgb")
    display = context.load_context(str(f), composite_alpha=True, color_mode="icc-srgb", coordinate_frame="display")
    try:
        assert (native.width,native.height)==(32,24)
        assert (display.width,display.height)==(24,32)
        assert np.array_equal(np.rot90(native.rgb, -1), display.rgb)
        assert display.pil.getexif()[274]==6
        assert display.color_view == native.color_view
        assert display.source_orientation["applied_by"]=="blindsight"
        crop = mcp_server._extract_from_source(str(f), modules=["colors"], crop=(.5,.5,1.,1.),
                    color_mode="icc-srgb", coordinate_frame="display")
        expected = tmp_path / "crop.png"
        display.visual_pil.crop((12,16,24,32)).save(expected)
        assert crop.get("colors").data == extract(str(expected), modules=["colors"]).get("colors").data
        assert crop.color_view == display.color_view
        assert crop.region["coordinate_frame"]=="crop-local-display"
    finally:
        native.pil.close()
        display.pil.close()


def _chunk(name, data):
    return struct.pack(">I",len(data))+name+data+struct.pack(">I",zlib.crc32(name+data)&0xffffffff)


def _chunks(b):
    i=8
    out=[]
    while i<len(b):
        n=struct.unpack_from(">I",b,i)[0]
        out.append((b[i+4:i+8],b[i+8:i+8+n]))
        i+=n+12
    return out


@pytest.mark.parametrize("variant", ["duplicate","late","srgb","cicp","truncated","trailing","bad-crc","name","oversize"])
def test_png_profile_metadata_refusal(tmp_path, srgb, variant):
    f=tmp_path/"valid.png"
    Image.new("RGB",(16,16),"red").save(f,icc_profile=srgb)
    parts=_chunks(f.read_bytes())
    p=next(i for i,x in enumerate(parts) if x[0]==b"iCCP")
    item=parts[p]
    if variant=="duplicate":parts=parts[:p]+[item]+parts[p:]
    elif variant=="late":parts=[x for x in parts if x[0]!=b"iCCP"][:-1]+[item,parts[-1]]
    elif variant=="srgb":parts=parts[:p]+[(b"sRGB",b"\0")]+parts[p:]
    elif variant=="cicp":parts=parts[:p]+[(b"cICP",bytes([1,13,0,1]))]+parts[p:]
    elif variant=="truncated":parts[p]=(b"iCCP",b"ICC\0\0"+zlib.compress(srgb)[:-4])
    elif variant=="trailing":parts[p]=(b"iCCP",b"ICC\0\0"+zlib.compress(srgb)+b"x")
    elif variant=="name":parts[p]=(b"iCCP",b" bad\0\0"+zlib.compress(srgb))
    elif variant=="oversize":parts[p]=(b"iCCP",b"ICC\0\0"+zlib.compress(b"\0"*(cm.MAX_ICC_BYTES+1)))
    raw=b"\x89PNG\r\n\x1a\n"+b"".join(_chunk(*x) for x in parts)
    if variant=="bad-crc":
        o=raw.index(b"iCCP");n=struct.unpack_from(">I",raw,o-4)[0]
        b=bytearray(raw);b[o+4+n]^=1;raw=bytes(b)
    f.write_bytes(raw)
    with pytest.raises((ValueError,OSError)):
        extract(str(f),modules=["colors"],color_mode="icc-srgb")


def test_png_iccp_must_precede_plte(tmp_path, swapped, capsys):
    # All chunks retain valid CRCs; only the iCCP order is invalid (PNG 3 §5.6).
    path = tmp_path / "palette.png"
    im = Image.new("P", (16, 16), 0)
    im.putpalette([153, 0, 0] + [0] * 765)
    im.save(path, icc_profile=swapped, bits=8)
    good = extract(str(path), modules=["colors"], color_mode="icc-srgb")
    assert good.get("colors").data["dominant"][0]["hex"] == "#009900"
    before = extract(str(path), modules=["stats", "colors"]).to_json()
    before_crop = mcp_server._extract_from_source(
        str(path), modules=["stats", "colors"], crop=(0, 0, .5, .5)).to_json()
    parts = _chunks(path.read_bytes())
    i = next(i for i, (name, _) in enumerate(parts) if name == b"iCCP")
    profile = parts.pop(i)
    j = next(i for i, (name, _) in enumerate(parts) if name == b"PLTE")
    parts.insert(j + 1, profile)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + b"".join(_chunk(*x) for x in parts))
    assert extract(str(path), modules=["stats", "colors"]).to_json() == before
    assert mcp_server._extract_from_source(
        str(path), modules=["stats", "colors"], crop=(0, 0, .5, .5)).to_json() == before_crop
    with pytest.raises(ValueError, match="late or duplicate PNG iCCP"):
        extract(str(path), modules=["colors"], color_mode="icc-srgb")
    with pytest.raises(ValueError, match="late or duplicate PNG iCCP"):
        mcp_server._extract_from_source(
            str(path), modules=["colors"], crop=(0, 0, .5, .5), color_mode="icc-srgb")
    assert main([str(path), "--color-mode", "icc-srgb", "-m", "colors", "-f", "json"]) == 1
    captured = capsys.readouterr()
    assert not captured.out and "late or duplicate PNG iCCP" in captured.err


@pytest.mark.parametrize("variant", ["size","signature","version","class","offset","duplicate","count","lut","overlap"])
def test_icc_header_and_tag_refusal(tmp_path, srgb, variant):
    b=bytearray(srgb)
    tags=_tags(b);pos=list(tags.values())
    if variant=="size":struct.pack_into(">I",b,0,len(b)+8)
    elif variant=="signature":b[36:40]=b"xxxx"
    elif variant=="version":b[8]=5
    elif variant=="class":b[12:16]=b"link"
    elif variant=="offset":struct.pack_into(">I",b,pos[0]+4,len(b)+4)
    elif variant=="duplicate":b[pos[1]:pos[1]+4]=b[pos[0]:pos[0]+4]
    elif variant=="count":struct.pack_into(">I",b,128,65535)
    elif variant=="lut":b[pos[0]:pos[0]+4]=b"A2B0"
    elif variant=="overlap":
        off=struct.unpack_from(">I",b,pos[0]+4)[0]
        struct.pack_into(">II",b,pos[1]+4,off+4,8)
    f=tmp_path/"bad.png";Image.new("RGB",(16,16),"red").save(f,icc_profile=bytes(b))
    with pytest.raises(ValueError):
        extract(str(f),modules=["colors"],color_mode="icc-srgb")


def _jpeg_parts(raw):
    i=2;out=[]
    while i<len(raw):
        assert raw[i]==255
        marker=raw[i+1]
        if marker==0xda:return out,raw[i:]
        n=struct.unpack_from(">H",raw,i+2)[0]
        out.append((marker,raw[i:i+n+2]));i+=n+2
    raise AssertionError("no SOS")


@pytest.mark.parametrize("variant", ["valid","missing","duplicate","zero","conflict","reordered"])
def test_rgb_multichunk_jpeg_profile_sequence(tmp_path, srgb, variant):
    # Appending unused padded profile bytes makes a valid matrix profile span
    # multiple APP2 chunks; tests the sequence on supported RGB, not CMYK.
    b=bytearray(srgb);b.extend(b"\0"*(70000-len(b)));struct.pack_into(">I",b,0,len(b))
    f=tmp_path/"rgb.jpg"
    Image.new("RGB",(16,16),(90,120,150)).save(f,icc_profile=bytes(b),quality=100)
    parts,tail=_jpeg_parts(f.read_bytes())
    ix=[i for i,(m,d) in enumerate(parts) if m==0xe2 and d[4:16]==b"ICC_PROFILE\0"]
    assert len(ix)==2
    i,j=ix
    if variant=="missing":parts=parts[:i]+parts[i+1:]
    elif variant=="duplicate":parts=parts[:i]+[parts[i]]+parts[i:]
    elif variant in ("zero","conflict"):
        mark,data=parts[i];d=bytearray(data)
        if variant=="zero":d[16]=0
        else:d[17]=3
        parts[i]=(mark,bytes(d))
    elif variant=="reordered":parts[i],parts[j]=parts[j],parts[i]
    f.write_bytes(b"\xff\xd8"+b"".join(p[1] for p in parts)+tail)
    if variant in ("valid","reordered"):
        result=extract(str(f),modules=["colors"],color_mode="icc-srgb")
        assert result.color_view["profile_bytes"]==70000
    else:
        with pytest.raises(ValueError,match="JPEG ICC|decoder ICC"):
            extract(str(f),modules=["colors"],color_mode="icc-srgb")


@pytest.mark.parametrize("mode,extension", [("RGB","png"),("L","jpg"),("CMYK","jpg"),("RGB","tiff"),("I;16","png")])
def test_untagged_and_unsupported(tmp_path, srgb, mode,extension):
    f=tmp_path/("source."+extension)
    im=Image.new(mode,(16,16))
    im.save(f,**({"icc_profile":srgb} if extension=="tiff" or mode=="I;16" else {}))
    with pytest.raises(ValueError):
        extract(str(f),modules=["colors"],color_mode="icc-srgb")


def test_mismatch_untagged_and_resource_before_decode(tmp_path, srgb, monkeypatch):
    f=tmp_path/"valid.png";Image.new("RGB",(32,32),"red").save(f,icc_profile=srgb)
    monkeypatch.setattr(context,"load_measured_image",lambda *a,**k:pytest.fail("decoded before validation"))
    monkeypatch.setattr(cm,"MAX_COLOR_PIXELS",100)
    with pytest.raises(ValueError,match="pixel cap"):
        extract(str(f),modules=["colors"],color_mode="icc-srgb")
    monkeypatch.setattr(cm,"MAX_COLOR_SOURCE_BYTES",10)
    with pytest.raises(ValueError,match="source byte cap"):
        extract(str(f),modules=["colors"],color_mode="icc-srgb")


@pytest.mark.parametrize("bad", [None,True,1,"srgb","display"])
def test_option_before_io(bad):
    with pytest.raises(SelectionError,match="color_mode"):
        extract("missing-file.png",modules=["colors"],color_mode=bad)


def test_missing_lcms_no_default_regression(tmp_path, srgb, monkeypatch):
    f=tmp_path/"source.png";Image.new("RGB",(8,8),"red").save(f,icc_profile=srgb)
    orig=features.check
    monkeypatch.setattr(features,"check",lambda n:False if n=="littlecms2" else orig(n))
    assert extract(str(f),modules=["colors"]).get("colors").available
    with pytest.raises(ValueError,match="LittleCMS"):
        extract(str(f),modules=["colors"],color_mode="icc-srgb")


def test_cli_and_mcp_reject_pairwise(tmp_path,srgb,capsys):
    f=tmp_path/"source.png";Image.new("RGB",(16,16),"red").save(f,icc_profile=srgb)
    assert main([str(f),"--locate-in",str(f),"--color-mode","icc-srgb"])==2
    assert "does not accept extraction options" in capsys.readouterr().err
    with pytest.raises(mcp_server.SourceError,match="ICC"):
        mcp_server._tool_locate_image({"query":str(f),"reference":str(f),"color_mode":"icc-srgb"})


def test_animation_refusal(tmp_path,srgb):
    f=tmp_path/"animation.png"
    im=Image.new("RGB",(16,16),"red")
    im.save(f,icc_profile=srgb,save_all=True,append_images=[Image.new("RGB",im.size,"blue")],duration=100,loop=0)
    with pytest.raises(ValueError,match="still"):
        extract(str(f),modules=["colors"],color_mode="icc-srgb")
    with pytest.raises(SelectionError,match="still"):
        extract(str(f),modules=["colors"],color_mode="icc-srgb",frame_index=1)
