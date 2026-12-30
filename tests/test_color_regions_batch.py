"""Bounded exact native query reuse; original per-query result contract."""
from __future__ import annotations

import json
import struct
import zlib

import numpy as np
from PIL import Image
import pytest

from blindsight import measure_color_regions, measure_color_regions_batch, mcp_server
from blindsight.cli import main
from blindsight import color_regions as colors


def save(tmp_path, im, name="sample.png", **kwargs):
    p = tmp_path/name
    im.save(p, **kwargs)
    return p


def call_batch(args):
    return mcp_server.handle_message({"jsonrpc":"2.0","id":1,"method":"tools/call",
      "params":{"name":"measure_color_regions_batch","arguments":args}})["result"]


def test_ordered_batch_exact_and_one_decode(tmp_path, monkeypatch):
    a=np.full((40,40,3),255,np.uint8);a[::2,::2]=0
    p=save(tmp_path,Image.fromarray(a))
    queries=[{"color":"#000000"},{"color":"#000000","min_pixels":2},
             {"color":"#FF00FF","crop":[.25,.25,.75,.75]},
             {"color":"#ffffff","crop":[0,0,.025,.025]},
             {"color":"#000000"}]
    expected=[measure_color_regions(p,**q) for q in queries]
    counts={"open":0,"load":0}
    original_open=Image.open;original_load=colors.load_measured_source
    def opened(*args,**kwargs):
        counts["open"]+=1
        return original_open(*args,**kwargs)
    def loaded(*args,**kwargs):
        counts["load"]+=1
        return original_load(*args,**kwargs)
    monkeypatch.setattr(Image,"open",opened)
    monkeypatch.setattr(colors,"load_measured_source",loaded)
    actual=measure_color_regions_batch(p,queries)
    assert actual=={"results":expected} and counts=={"open":1,"load":1}
    assert [r["status"] for r in actual["results"]]==["component_cap","measured","no_match","no_match","component_cap"]
    assert actual["results"][0] is not actual["results"][-1]


@pytest.mark.parametrize("queries", [
    None, [], (), [{"color":"#000000"}]*9,
    [None], [{}], [{"color":"red"}], [{"color":"#000000","other":0}],
    [{"color":"#000000","tolerance":False}], [{"color":"#000000","tolerance":256}],
    [{"color":"#000000","min_pixels":0}], [{"color":"#000000","min_pixels":1.0}],
    [{"color":"#000000","crop":None}], [{"color":"#000000","crop":[0,0,0,1]}],
    [{"color":"#000000","crop":[False,0,1,1]}],
    [{"color":"#000000","crop":[0,0,float("nan"),1]}],
    [{"color":"#000000"},{"color":"#ff0000","bad":True}],
])
def test_all_queries_validated_before_path(queries):
    class Unread:
        def __fspath__(self):
            pytest.fail("invalid later query reached path")
    with pytest.raises(ValueError,match="quer"):
        measure_color_regions_batch(Unread(),queries)


def test_aggregate_and_later_physical_box_before_decode(tmp_path, monkeypatch):
    p=save(tmp_path,Image.new("RGB",(1000,1000),"red"))
    query={"color":"#000000"}
    exact=measure_color_regions_batch(p,[query]*8)
    assert len(exact["results"])==8 and all(d["status"]=="no_match" for d in exact["results"])
    p2=save(tmp_path,Image.new("RGB",(1001,1000),"red"),name="slightly-larger.png")
    def forbidden(*args,**kwargs):
        pytest.fail("invalid batch attempted source decode or measurement")
    monkeypatch.setattr(colors,"load_measured_source",forbidden)
    monkeypatch.setattr(colors,"_measure",forbidden)
    with pytest.raises(ValueError,match="8000000 measured pixels"):
        measure_color_regions_batch(p2,[query]*8)
    with pytest.raises(ValueError,match="smaller than 1x1"):
        measure_color_regions_batch(p,[query,{"color":"#ff0000","crop":[0,0,.0001,.0001]}])


def test_original_caps_and_abstentions(tmp_path):
    q=[{"color":"#ff0000","crop":[0,0,.001,1]},{"color":"#ffffff"}]
    for size in [(4097,1),(4000,2251)]:
        p=save(tmp_path,Image.new("RGB",size,"red"))
        assert measure_color_regions_batch(p,q)=={"results":[measure_color_regions(p,**x) for x in q]}
    p=save(tmp_path,Image.new("RGB",(2001,2000),"red"))
    assert measure_color_regions(p,**q[0])["status"]=="measured"
    assert all(r["reason"]=="input_cap" for r in measure_color_regions_batch(p,q)["results"])
    large=tmp_path/"bytes.bin"
    with large.open("wb") as f:f.truncate(32*1024*1024+1)
    assert measure_color_regions_batch(large,q)=={"results":[measure_color_regions(large,**x) for x in q]}
    tiff=save(tmp_path,Image.new("RGB",(5,5),"red"),"unsupported.tiff")
    gif=save(tmp_path,Image.new("RGB",(5,5),"red"),"animated.gif",
             save_all=True,append_images=[Image.new("RGB",(5,5),"blue")],duration=50)
    for p in (tiff,gif):
        assert measure_color_regions_batch(p,q)=={"results":[measure_color_regions(p,**x) for x in q]}


@pytest.mark.parametrize("kind", ["alpha","palette","gray16","jpeg","icc","gif","webp"])
def test_batch_native_raster_semantics(tmp_path,kind):
    if kind=="alpha":
        im=Image.new("RGBA",(8,8),(0,0,255,128));im.paste((5,6,7,0),(0,0,4,8))
        p=save(tmp_path,im)
        candidates=["#ffffff","#7f7fff","#050607"]
    elif kind=="palette":
        im=Image.new("P",(8,8));im.putpalette([255,0,0,0,255,0]+[0]*762)
        im.paste(1,(4,0,8,8));p=save(tmp_path,im,transparency=0)
        candidates=["#ff0000","#ffffff","#00ff00"]
    elif kind=="gray16":
        p=save(tmp_path,Image.fromarray(np.arange(64,dtype=np.uint16).reshape(8,8)*1000))
        candidates=["#808080","#000000","#ffffff"]
    elif kind=="icc":
        from pathlib import Path
        p=Path(__file__).resolve().parents[1]/"examples/icc-color/swapped.png"
        candidates=["#990000","#009900","#ffffff"]
    else:
        im=Image.new("RGB",(8,8),"red")
        exif=Image.Exif();exif[274]=6
        p=save(tmp_path,im,"sample."+kind,**({"exif":exif} if kind=="jpeg" else {}))
        candidates=["#ff0000","#ffffff","#000000"]
    q=[{"color":c,"tolerance":1,"crop":[.25,.125,.875,.75]} for c in candidates]+[{"color":candidates[0]}]
    assert measure_color_regions_batch(p,q)=={"results":[measure_color_regions(p,**x) for x in q]}


def test_error_paths_and_shared_defensive_decoder_guards(tmp_path,monkeypatch):
    q=[{"color":"#000000"}]*2
    with pytest.raises(FileNotFoundError):
        measure_color_regions_batch(tmp_path/"missing.png",q)
    with pytest.raises(ValueError,match="regular local image"):
        measure_color_regions_batch(tmp_path,q)
    p=save(tmp_path,Image.new("RGB",(20,20),"red"))
    # Corrupt source that opens but cannot decode.
    corrupted=tmp_path/"truncated.png";raw=p.read_bytes();corrupted.write_bytes(raw[:len(raw)//2])
    # Pillow may reject this tiny PNG during header parsing; either failure is propagated.
    with pytest.raises(OSError):
        measure_color_regions_batch(corrupted,q)
    def chunk(name,data):
        return struct.pack(">I",len(data))+name+data+struct.pack(">I",zlib.crc32(name+data)&0xffffffff)
    keyed=tmp_path/"keyed.png"
    keyed.write_bytes(b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",2,1,16,2,0,0,0))
        +chunk(b"tRNS",struct.pack(">3H",1000,2000,3000))
        +chunk(b"IDAT",zlib.compress(b"\0"+struct.pack(">6H",1000,2000,3000,1000,2000,3001)))+chunk(b"IEND",b""))
    with pytest.raises(ValueError,match="16-bit PNG transparency"):
        measure_color_regions_batch(keyed,q)
    # Defensive decoder metadata guards, using a supported still file as the input.
    def animated(*args,**kwargs):
        return None,None,{"frame":1}
    monkeypatch.setattr(colors,"load_measured_source",animated)
    assert measure_color_regions_batch(p,q)["results"][0]["reason"]=="animated_image"
    def changed(im,**kwargs):
        im._size=(21,20)
        return None,None,None
    monkeypatch.setattr(colors,"load_measured_source",changed)
    assert measure_color_regions_batch(p,q)["results"][0]["reason"]=="decoded_size_changed"
    monkeypatch.setattr(colors,"cv2",None)
    with pytest.raises(RuntimeError,match="OpenCV"):
        measure_color_regions_batch(p,q)


def test_no_partial_exception_result(tmp_path,monkeypatch,capsys):
    p=save(tmp_path,Image.new("RGB",(20,20),"red"))
    q=[{"color":"#ff0000"},{"color":"#ffffff"}]
    original=colors._measure;seen=[]
    def measure(rgb,c,*args):
        seen.append(c)
        if len(seen)==2:raise RuntimeError("measurement interrupted")
        return original(rgb,c,*args)
    monkeypatch.setattr(colors,"_measure",measure)
    with pytest.raises(RuntimeError,match="interrupted"):
        measure_color_regions_batch(p,q)
    assert len(seen)==2
    seen.clear()
    r=call_batch({"source":str(p),"queries":q,"format":"json"})
    assert r["isError"] and "structuredContent" not in r and "interrupted" in r["content"][0]["text"]
    seen.clear()
    output=tmp_path/"unchanged.json"
    output.write_text("keep")
    assert main([str(p),"--measure-colors",json.dumps(q),"-o",str(output)])==1
    assert output.read_text()=="keep" and "interrupted" in capsys.readouterr().err


def test_batch_cli_and_mcp_text_json(tmp_path,capsys):
    p=save(tmp_path,Image.new("RGB",(8,8),"red"))
    q=[{"color":"#ff0000"},{"color":"#ffffff","crop":[0,0,.5,.5]}]
    expected=measure_color_regions_batch(p,q)
    args=[str(p),"--measure-colors",json.dumps(q)]
    assert main([*args,"-f","json"])==0
    assert json.loads(capsys.readouterr().out)==expected
    assert main(args)==0 and "Query 2" in capsys.readouterr().out
    req={"source":str(p),"queries":q}
    assert json.loads(call_batch({**req,"format":"json"})["content"][0]["text"])==expected
    assert "Query 2" in call_batch(req)["content"][0]["text"]
    for bad in ({"format":"xml"},{"source":None},{"extra":1},{"queries":[]},
                {"queries":[{"color":"#ff0000"},{"color":"#ffffff","crop":None}]},
                {"source":"https://example.invalid/image.png"}):
        error=call_batch({**req,**bad})
        assert error["isError"] and "structuredContent" not in error


@pytest.mark.parametrize("payload",["{","{}","[]","[{\"color\":\"#ffffff\",\"color\":\"#000000\"}]",
    '[{"color":"#000000","crop":[0,0,NaN,1]}]'," "*16385])
def test_batch_cli_bad_json_pre_io(payload,capsys):
    assert main(["missing.png","--measure-colors",payload])==1
    assert "error:" in capsys.readouterr().err


@pytest.mark.parametrize("extra",[
    ["--measure-color","#ffffff"],["--locate-in","other.png"],["--crop","0","0","1","1"],
    ["--measure-colors",'[{"color":"#000000"}]'],
])
def test_batch_conflicts_are_parser_errors(extra,capsys):
    with pytest.raises(SystemExit) as exc:
        main(["missing.png","--measure-colors",'[{"color":"#ffffff"}]',*extra])
    assert exc.value.code==2


@pytest.mark.parametrize("extra",[
    ["--color-tolerance","1"],["--color-min-pixels","1"],["--map-crop","x.json"],
    ["-m","stats"],["--coordinate-frame","display"],["--page-index","1"],
])
def test_batch_extraction_conflict_pre_io(extra,capsys):
    assert main(["missing.png","--measure-colors",'[{"color":"#ffffff"}]',*extra])==2
    assert "error:" in capsys.readouterr().err
