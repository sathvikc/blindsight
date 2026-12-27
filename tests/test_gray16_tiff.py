"""Opaque still unsigned TIFF MINISBLACK proxy, not a new TIFF decoder."""
import struct
import numpy as np
from PIL import Image
import pytest

from blindsight import extract, measure_color_regions
from blindsight.context import load_context
from blindsight.mcp_server import _extract_from_source

MODULES=["stats","colors","structure","indexed_color"]

def expected(samples):
    return np.repeat(((samples.astype(np.uint32)*255+32767)//65535
                      ).astype(np.uint8)[...,None],3,axis=2)

def oriented(a,code):
    return {1:lambda x:x,2:np.fliplr,3:lambda x:np.rot90(x,2),4:np.flipud,
            5:lambda x:x.T,6:lambda x:np.rot90(x,3),
            7:lambda x:np.rot90(x.T,2),8:np.rot90}[code](a)

@pytest.mark.parametrize("dtype",["<u2",">u2"])
@pytest.mark.parametrize("compression",["raw","tiff_lzw","tiff_adobe_deflate","packbits"])
def test_tiff16_full_range_and_pairwise(tmp_path,dtype,compression):
    samples=np.arange(65536,dtype=np.uint16).reshape(256,256)
    path=tmp_path/"gray.tif"
    Image.fromarray(samples.astype(dtype)).save(path,compression=compression)
    ctx=load_context(path,composite_alpha=True)
    with ctx.pil:
        np.testing.assert_array_equal(np.asarray(ctx.pil),samples)
        assert ctx.visual_pil.mode=="RGB"
        np.testing.assert_array_equal(ctx.rgb,expected(samples))
        assert ctx.image_view is None
    pair=load_context(path)
    with pair.pil:
        assert pair.visual_pil is pair.pil
        np.testing.assert_array_equal(pair.rgb,np.asarray(pair.pil.convert("RGB")))
    # These APIs deliberately retain their existing TIFF restrictions.
    assert measure_color_regions(path,"#808080")["reason"]=="unsupported_format"
    with pytest.raises(ValueError,match="sample layout"):
        extract(path,page_index=0,modules=["stats"])
    with pytest.raises(ValueError):
        extract(path,color_mode="icc-srgb",modules=["stats"])

@pytest.mark.parametrize("code",range(1,9))
def test_tiff16_native_and_display_crop(tmp_path,code):
    s=(np.arange(16*11,dtype=np.uint16).reshape(11,16)*341)
    p=tmp_path/"gray.tif"
    # Literal classic TIFF with stored dimensions, orientation and one strip.
    # Avoid relying on the same writer/decoder's orientation conventions.
    h,w=s.shape
    entries=[(256,4,w),(257,4,h),(258,3,16),(259,3,1),(262,3,1),
             (273,4,8+2+12*12+4),(274,3,code),(277,3,1),
             (278,4,h),(279,4,s.nbytes),(284,3,1),(339,3,1)]
    p.write_bytes(b"II*\0"+struct.pack("<I",8)+struct.pack("<H",len(entries))+
                  b"".join(struct.pack("<HHI",tag,kind,1)+
                           (struct.pack("<H",v)+b"\0\0" if kind==3 else struct.pack("<I",v))
                           for tag,kind,v in entries)+b"\0"*4+s.astype("<u2").tobytes())
    if code in (5,6,7,8):
        # The raw rectangular TIFF path on some Pillow builds cannot
        # establish orientation. Preserve refusal; compressed TIFF uses the
        # separately verified libtiff path for these orientations.
        with Image.open(p) as raw:
            raw.load()
            decoder_verified = raw.size == (h,w) and raw.getexif().get(274) is None
        if not decoder_verified:
            with pytest.raises(ValueError,match="orientation"):
                extract(p,modules=MODULES)
        else:
            ctx=load_context(p,composite_alpha=True)
            with ctx.pil:
                np.testing.assert_array_equal(ctx.rgb,expected(oriented(s,code)))
        Image.fromarray(s).save(p,tiffinfo={274:code},compression="tiff_adobe_deflate")
    ref=Image.fromarray(expected(oriented(s,code)))
    q=tmp_path/"proxy.png"
    ref.save(q)
    want=extract(q,modules=MODULES)
    for frame in ("native","display"):
        d=extract(p,modules=MODULES,coordinate_frame=frame)
        assert d.to_json()["modules"]==want.to_json()["modules"]
        crop=(.125,.2,.875,.8)
        w,h=ref.size;box=tuple(round(v*n) for v,n in zip(crop,(w,h,w,h)))
        ref.crop(box).save(q)
        got=_extract_from_source(str(p),modules=MODULES,crop=crop,coordinate_frame=frame)
        assert got.region["box_pixels"]==list(box)
        assert got.to_json()["modules"]==extract(q,modules=MODULES).to_json()["modules"]
        assert got.region["exif_applied"]==(code!=1)

def test_multi_page_legacy_unchanged(tmp_path):
    s=np.arange(64,dtype=np.uint16).reshape(8,8)*1000
    p=tmp_path/"multi.tif"
    a=Image.fromarray(s);a.save(p,save_all=True,append_images=[a])
    c=load_context(p,composite_alpha=True)
    with c.pil:
        assert c.pil.is_animated
        np.testing.assert_array_equal(c.rgb,np.asarray(c.pil.convert("RGB")))
    with pytest.raises(ValueError,match="sample layout"):
        extract(p,modules=["stats"],page_index=1)
