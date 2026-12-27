"""Explicit main-directory selection retains native page-local evidence."""
import hashlib
import json
import struct
import subprocess
import sys

import numpy as np
import pytest
from PIL import Image

from blindsight import extract
from blindsight.context import load_context
from blindsight.extractor import SelectionError
from blindsight.mcp_server import _extract_from_source, _handle_tools_call
from blindsight.region_mapping import _crop_source_region
from blindsight.tiff_pages import MAX_PAGE_SOURCE_BYTES


def _page_fixture(tmp_path,compression="raw"):
    first=Image.new("RGB",(20,25),"red")
    second=Image.fromarray(np.arange(33*37*3,dtype=np.uint8).reshape(33,37,3))
    path=tmp_path/"mixed.tif"
    first.save(path,save_all=True,append_images=[second],compression=compression)
    return path,second


@pytest.mark.parametrize("compression",["raw","tiff_lzw","tiff_adobe_deflate","packbits"])
def test_page_pixel_selection(tmp_path,compression):
    path,second=_page_fixture(tmp_path,compression)
    before=hashlib.sha256(path.read_bytes()).digest()
    a=load_context(path,composite_alpha=True,page_index=1)
    assert np.array_equal(a.rgb,np.asarray(second))
    d=extract(path,modules=["colors","indexed_color"],page_index=1)
    assert (d.width,d.height)==second.size
    assert d.source_page=={"format":"TIFF","ifd_index":1,"next_ifd_present":False,"coordinate_frame":"page-local-decoder-normalized"}
    assert d.source_frame is None
    assert "source page: TIFF main-directory index 1" in d.to_text()
    original=extract(path,modules=["colors"])
    explicit=extract(path,modules=["colors"],page_index=0)
    assert original.source_page is None and "source_page" not in original.to_json()
    assert explicit.source_page["next_ifd_present"] is True
    assert (original.width,original.height)==(20,25)
    assert original.get("colors").data==explicit.get("colors").data
    assert hashlib.sha256(path.read_bytes()).digest()==before


@pytest.mark.parametrize("idx",[-1,512,True,1.0,"1"])
def test_invalid_page_before_io(idx):
    with pytest.raises(SelectionError,match="page_index"):
        extract("/not/a/file",page_index=idx)


@pytest.mark.parametrize("opts",[{"frame_index":1},{"coordinate_frame":"display"},{"color_mode":"icc-srgb"}])
def test_invalid_combination_before_io(opts):
    with pytest.raises(SelectionError):
        extract("/not/a/file",page_index=0,**opts)


def test_pairwise_loader_rejects(tmp_path):
    p,_=_page_fixture(tmp_path)
    with pytest.raises(ValueError,match="pairwise"):
        load_context(p,page_index=1)


def test_missing_page_and_non_tiff(tmp_path):
    p,_=_page_fixture(tmp_path)
    with pytest.raises(ValueError,match="outside"):
        extract(p,page_index=2)
    png=tmp_path/"one.png";Image.new("RGB",(10,10)).save(png)
    with pytest.raises(ValueError,match="classic TIFF"):
        extract(png,page_index=0)
    # The old frame option remains animation-only.
    with pytest.raises(ValueError,match="later frame"):
        extract(p,frame_index=1)


def test_selected_page_crop_geometry_and_refusal(tmp_path):
    path,second=_page_fixture(tmp_path)
    modules=["colors","indexed_color"]
    d=_extract_from_source(str(path),modules=modules,page_index=1,crop=(.1,.2,.8,.9))
    l,t,r,b=d.region["box_pixels"]
    assert [l,t,r,b]==[round(.1*37),round(.2*33),round(.8*37),round(.9*33)]
    assert d.region["coordinate_frame"]=="crop-local-tiff-page"
    assert d.region["page_index"]==d.source_page["ifd_index"]==1
    assert d.source_frame is None
    p=tmp_path/"known.png";second.crop((l,t,r,b)).save(p)
    s=extract(p,modules=modules)
    assert all(d.get(k).data==s.get(k).data for k in modules)
    with pytest.raises(ValueError,match="TIFF page crop"):
        _crop_source_region(d.to_json(),[0,0,1,1],second.size)
    with pytest.raises(ValueError,match="native encoded"):
        _crop_source_region(d.region,[0,0,1,1],second.size)
    with pytest.raises(ValueError,match="native encoded"):
        _crop_source_region(dict(d.region,coordinate_frame="crop-local-encoded"),[0,0,1,1],second.size)


def test_mcp_and_cli_explicit_selection(tmp_path):
    p,_=_page_fixture(tmp_path)
    argv=[sys.executable,"-m","blindsight",str(p),"-m","colors","--page-index","1","-f","json"]
    expected=extract(str(p),modules=["colors"],page_index=1).to_json()
    assert json.loads(subprocess.check_output(argv,text=True))==expected
    for strict in (False,True):
        r=_handle_tools_call({"name":"describe_image","arguments":{"source":str(p),"modules":["colors"],"page_index":1,"format":"json"}},structured=True,json_only=strict)
        assert not r["isError"] and r["structuredContent"]==expected
    bad=_handle_tools_call({"name":"describe_image","arguments":{"source":"not-a-file","page_index":None}})
    assert bad["isError"] and "page_index" in bad["content"][0]["text"]
    pair=subprocess.run([sys.executable,"-m","blindsight",str(p),"--locate-in",str(p),"--page-index","1"],capture_output=True,text=True)
    assert pair.returncode!=0


def test_cycle_and_bad_header(tmp_path):
    p,_=_page_fixture(tmp_path)
    raw=bytearray(p.read_bytes())
    endian="<" if raw[:2]==b"II" else ">"
    first=struct.unpack_from(endian+"I",raw,4)[0]
    n=struct.unpack_from(endian+"H",raw,first)[0]
    nxt=first+2+n*12
    struct.pack_into(endian+"I",raw,nxt,first)
    p.write_bytes(raw)
    for index in (0,1):
        with pytest.raises(ValueError,match="cyclic"):extract(p,page_index=index)
    struct.pack_into(endian+"H",raw,2,43)
    p.write_bytes(raw)
    with pytest.raises(ValueError,match="BigTIFF"):extract(p,page_index=0)


def test_size_bound_before_read(tmp_path):
    p=tmp_path/"oversized.tif"
    with p.open("wb") as f:f.truncate(MAX_PAGE_SOURCE_BYTES+1)
    with pytest.raises(ValueError,match="bounded regular file"):
        extract(p,page_index=0)


def test_no_nested_or_private_tags(tmp_path):
    p,_=_page_fixture(tmp_path)
    raw=bytearray(p.read_bytes())
    endian="<" if raw[:2]==b"II" else ">"
    first=struct.unpack_from(endian+"I",raw,4)[0]
    # Unknown/private tag in otherwise valid IFD; refuse before decoder.
    struct.pack_into(endian+"H",raw,first+2,65000)
    p.write_bytes(raw)
    with pytest.raises(ValueError,match="unsupported"):
        extract(p,page_index=0)


def test_short_group4_strip_refuses_before_decoder(tmp_path):
    """libtiff can silently return a raster from a one-byte G4 strip."""
    p=tmp_path/"fax.tif"
    a=Image.new("1",(64,64),1);b=Image.new("1",(64,64),0)
    a.save(p,save_all=True,append_images=[b],compression="group4")
    assert np.asarray(load_context(p,composite_alpha=True,page_index=1).visual_pil).max()==0
    raw=bytearray(p.read_bytes());e="<" if raw[:2]==b"II" else ">"
    o=struct.unpack_from(e+"I",raw,4)[0]
    o=struct.unpack_from(e+"I",raw,o+2+12*struct.unpack_from(e+"H",raw,o)[0])[0]
    n=struct.unpack_from(e+"H",raw,o)[0]
    for i in range(n):
        pos=o+2+12*i
        tag,kind,count=struct.unpack_from(e+"HHI",raw,pos)
        if tag==279:
            assert count==1
            struct.pack_into(e+("H" if kind==3 else "I"),raw,pos+8,1)
            break
    else:pytest.fail("strip byte count missing")
    p.write_bytes(raw)
    with pytest.raises(ValueError,match="EOFB"):
        extract(p,page_index=1)
    # The first page does not decode or validate later compressed samples.
    assert extract(p,page_index=0,modules=["colors"]).source_page["next_ifd_present"]


def test_text_metadata_cap(tmp_path):
    from PIL import TiffImagePlugin
    p=tmp_path/"large-model.tif"
    metadata=TiffImagePlugin.ImageFileDirectory_v2()
    metadata[272]="x"*4096
    Image.new("RGB",(16,16)).save(p,tiffinfo=metadata)
    with pytest.raises(ValueError,match="ASCII metadata"):
        extract(p,page_index=0)


def _alias_source(tmp_path, mutation):
    """Construct valid raw pages, then change one offset without decoding."""
    p=tmp_path/(mutation+".tif")
    a=Image.new("L",(8,8),55)
    b=Image.new("L",(4,4),99)
    # A third large strip gives each deliberately moved short region enough
    # file bytes; the offset, not truncation, is the failure.
    c=Image.new("L",(64,64),123)
    a.save(p,save_all=True,append_images=[b,c],compression="raw",dpi=(300,300))
    raw=bytearray(p.read_bytes())
    e="<" if raw[:2]==b"II" else ">"
    def directory(offset):
        n=struct.unpack_from(e+"H",raw,offset)[0]
        entries={struct.unpack_from(e+"H",raw,offset+2+12*i)[0]:offset+2+12*i for i in range(n)}
        return entries,offset+2+12*n
    def pointer(entries,tag):
        return struct.unpack_from(e+"I",raw,entries[tag]+8)[0]
    def set_pointer(entries,tag,value):
        struct.pack_into(e+"I",raw,entries[tag]+8,value)
    first=struct.unpack_from(e+"I",raw,4)[0]
    tags0,next0=directory(first)
    second=struct.unpack_from(e+"I",raw,next0)[0]
    tags1,next1=directory(second)
    if mutation=="selected-strip-earlier-ifd":
        set_pointer(tags1,273,first)
    elif mutation=="selected-payload-earlier-ifd":
        set_pointer(tags1,282,first)
    elif mutation=="earlier-strip-later-ifd":
        # The next pointer's two-byte count is adjacent to (not inside)
        # the corrupted earlier strip. The later IFD table overlaps it.
        set_pointer(tags0,273,second+2)
    elif mutation=="earlier-payload-later-ifd":
        set_pointer(tags0,282,second+2)
    elif mutation=="selected-strip-earlier-strip":
        set_pointer(tags1,273,pointer(tags0,273))
    elif mutation=="selected-payload-earlier-payload":
        set_pointer(tags1,282,pointer(tags0,282))
    elif mutation=="selected-strip-earlier-payload":
        set_pointer(tags1,273,pointer(tags0,282))
    elif mutation=="selected-payload-earlier-strip":
        set_pointer(tags1,282,pointer(tags0,273))
    elif mutation=="selected-payload-same-page-payload":
        set_pointer(tags1,282,pointer(tags1,283))
    elif mutation=="selected-strip-same-page-payload":
        set_pointer(tags1,273,pointer(tags1,282))
    elif mutation=="selected-next-earlier-strip":
        struct.pack_into(e+"I",raw,next1,pointer(tags0,273))
    else:raise AssertionError(mutation)
    p.write_bytes(raw)
    return p


@pytest.mark.parametrize("mutation", [
    "selected-strip-earlier-ifd", "selected-payload-earlier-ifd",
    "earlier-strip-later-ifd", "earlier-payload-later-ifd",
    "selected-strip-earlier-strip", "selected-payload-earlier-payload",
    "selected-strip-earlier-payload", "selected-payload-earlier-strip",
    "selected-payload-same-page-payload", "selected-strip-same-page-payload",
    "selected-next-earlier-strip",
])
def test_checked_prefix_aliases_refuse(tmp_path, mutation):
    path=_alias_source(tmp_path,mutation)
    before=hashlib.sha256(path.read_bytes()).digest()
    with pytest.raises(ValueError,match="overlap"):
        extract(path,page_index=1,modules=["colors"])
    with pytest.raises(ValueError,match="overlap"):
        _extract_from_source(str(path),page_index=1,modules=["colors"],crop=(0,0,1,1))
    assert hashlib.sha256(path.read_bytes()).digest()==before
    # Only the checked prefix is verified; a bad later directory is not
    # decoded or implicitly followed when explicitly selecting page zero.
    # The earlier-data mutations end just after the next IFD count field.
    d=extract(path,page_index=0,modules=["colors"])
    assert d.source_page["ifd_index"]==0
