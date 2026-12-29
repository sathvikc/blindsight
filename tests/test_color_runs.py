"""Native scanline geometry uses exact independent pixel witnesses."""
import json

import jsonschema
import numpy as np
from PIL import Image
import pytest

from blindsight import measure_color_runs, measure_color_regions, mcp_server
from blindsight import color_regions
from blindsight.cli import main
from blindsight.mcp_schemas import OUTPUT_SCHEMAS
from blindsight.color_runs import run_color_query, render_color_runs

QUERY = {"color": "#FF0000", "axis": "rows", "positions": [0]}


def save(tmp_path, a, name="x.png"):
    p = tmp_path / name
    Image.fromarray(a).save(p)
    return p


def oracle(values, start, target, tolerance):
    matched = [i+start for i, rgb in enumerate(values)
               if all(abs(int(v)-t) <= tolerance for v, t in zip(rgb, target))]
    runs = []
    for i in matched:
        if runs and runs[-1][1] == i:
            runs[-1][1] += 1
        else:
            runs.append([i, i+1])
    return len(matched), runs


@pytest.mark.parametrize("axis", ["rows", "columns"])
@pytest.mark.parametrize("tolerance", [0, 1, 16, 255])
def test_independent_runs_and_old_roi(tmp_path, axis, tolerance):
    rng = np.random.default_rng(6)
    values = np.array([[255,0,0],[254,1,0],[239,16,16],[238,16,16],[0,0,0],[255,255,255]],dtype=np.uint8)
    a = values[rng.integers(len(values),size=(13,17))]
    p = save(tmp_path,a)
    positions = [0, 6, 0, 12]
    span = (2, 12)
    out = measure_color_runs(p, "#FF0000", axis=axis, positions=tuple(positions),span=span,tolerance=tolerance)
    assert out["positions"] == positions and out["span"] == list(span)
    assert out["image_size"] == [17,13] and out["color"]=="#ff0000"
    for index, strip in zip(positions,out["strips"]):
        sample = a[index,2:12] if axis=="rows" else a[2:12,index]
        count, runs = oracle(sample, 2,(255,0,0),tolerance)
        assert strip == {"index":index,"matched_pixels":count,"run_count":len(runs),"runs_complete":True,"runs":runs}
        # Inward half-pixel edge witness avoids binary-float rounding of prior normalized crops.
        x0,y0,x1,y1 = (2,index,12,index+1) if axis=="rows" else (index,2,index+1,12)
        crop=[(x0+.25)/17,(y0+.25)/13,(x1-.25)/17,(y1-.25)/13]
        old=measure_color_regions(p,"#ff0000",crop=crop,tolerance=tolerance)
        assert old["matched_pixels"]==count


def test_exact_cap_and_one_image_decode(tmp_path,monkeypatch):
    a=np.zeros((32,4096,3),np.uint8)
    a[:,:,0]=255
    a[0,1:255:2,0]=0
    # 128 red runs on first row when last run extends to edge; 2048 on remaining.
    a[1:,1::2,0]=0
    p=save(tmp_path,a)
    calls=[]
    old=color_regions.load_measured_source
    def load(*a,**k):
        calls.append(1)
        return old(*a,**k)
    monkeypatch.setattr(color_regions,"load_measured_source",load)
    result=measure_color_runs(p,"#ff0000",axis="rows",positions=list(range(32)))
    first,*rest=result["strips"]
    assert calls==[1] and first["run_count"]==128 and first["runs_complete"]
    assert len(first["runs"])==128 and first["runs"][-1]==[254,4096]
    assert all(s=={"index":i,"matched_pixels":2048,"run_count":2048,"runs_complete":False,"runs":[]} for i,s in enumerate(rest,1))
    assert result["span"]==[0,4096]
    jsonschema.validate(result, OUTPUT_SCHEMAS["measure_color_runs"])
    assert "intervals withheld" in render_color_runs(result)


@pytest.mark.parametrize("axis",["rows","columns"])
def test_single_pixel_and_zero(tmp_path,axis):
    p=save(tmp_path,np.array([[[255,0,0]]],np.uint8))
    out=measure_color_runs(p,"#ff0000",axis=axis,positions=[0,0])
    assert out["strips"]==[{"index":0,"matched_pixels":1,"run_count":1,"runs_complete":True,"runs":[[0,1]]}]*2
    assert measure_color_runs(p,"#000000",axis=axis,positions=[0])["strips"]==[{"index":0,"matched_pixels":0,"run_count":0,"runs_complete":True,"runs":[]}]


@pytest.mark.parametrize("opts", [
    {"color":"red"},{"axis":"x"},{"positions":[]},{"positions":None},{"positions":list(range(33))},
    {"positions":[False]},{"positions":[4096]},{"positions":[-1]},{"positions":[1.0]},
    {"span":[]},{"span":[0,0]},{"span":[0,4097]},{"span":[False,1]},{"span":[0,1.5]},{"span":"01"},
    {"tolerance":False},{"tolerance":256},
])
def test_options_before_io(opts):
    class Unread:
        def __fspath__(self):
            pytest.fail("invalid options used source")
    with pytest.raises(ValueError):
        measure_color_runs(Unread(),**(QUERY|opts))


@pytest.mark.parametrize("axis,opts",[("rows",{"positions":[0,3]}),("columns",{"span":[0,4]}),
                                     ("columns",{"positions":[2]}),("rows",{"span":[0,3]})])
def test_native_bounds_before_decode(tmp_path,monkeypatch,axis,opts):
    p=save(tmp_path,np.zeros((3,2,3),np.uint8))
    monkeypatch.setattr(color_regions,"load_measured_source",lambda *a,**k: pytest.fail("decoded invalid geometry"))
    with pytest.raises(ValueError,match="outside"):
        measure_color_runs(p,**(QUERY|{"axis":axis}|opts))


def test_rgba_and_gray16_same_native_contract(tmp_path):
    rgba=np.array([[[255,0,0,0],[255,0,0,128],[255,0,0,255]]],np.uint8)
    p=save(tmp_path,rgba)
    for color in ["#ffffff","#ff7f7f","#ff0000"]:
        out=measure_color_runs(p,color,axis="rows",positions=[0])
        assert out["strips"][0]["matched_pixels"]==measure_color_regions(p,color)["matched_pixels"]==1
    gray=save(tmp_path,np.array([[0,32768,65535]],np.uint16),"gray.png")
    for color in ["#000000","#808080","#ffffff"]:
        assert measure_color_runs(gray,color,axis="rows",positions=[0])["strips"][0]["matched_pixels"]==measure_color_regions(gray,color)["matched_pixels"]


@pytest.mark.parametrize("name",["unsupported.tiff","animated.gif","oversized.png"])
def test_abstention_no_counts(tmp_path,name):
    p=tmp_path/name
    if name=="animated.gif":
        Image.new("RGB",(2,2),"red").save(p,save_all=True,append_images=[Image.new("RGB",(2,2),"blue")])
    else:
        Image.new("RGB",(4097,1) if name=="oversized.png" else (2,2),"red").save(p)
    out=measure_color_runs(p,**QUERY)
    assert out["status"]=="abstain" and out["strips"]==[] and out["span"] is None
    assert out["reason"]==measure_color_regions(p,"#ff0000")["reason"]
    jsonschema.validate(out,OUTPUT_SCHEMAS["measure_color_runs"])
    assert out["reason"] in render_color_runs(out)


def call(args):
    return mcp_server.handle_message({"jsonrpc":"2.0","id":1,"method":"tools/call",
        "params":{"name":"measure_color_runs","arguments":args}})["result"]


def test_transports(tmp_path,capsys):
    p=save(tmp_path,np.array([[[255,0,0],[0,0,0],[255,0,0]]],np.uint8))
    expected=measure_color_runs(p,**QUERY)
    assert main([str(p),"--measure-color-runs",json.dumps(QUERY),"-f","json"])==0
    assert json.loads(capsys.readouterr().out)==expected
    assert main([str(p),"--measure-color-runs",json.dumps(QUERY)])==0
    assert capsys.readouterr().out.strip()==render_color_runs(expected)
    assert json.loads(call({"source":str(p),**QUERY,"format":"json"})["content"][0]["text"])==expected
    assert call({"source":str(p),**QUERY})["content"][0]["text"]==render_color_runs(expected)
    for bad in [{"format":"yaml"},{"source":1},{"span":None},{"crop":[0,0,1,1]}]:
        assert call({"source":str(p),**QUERY,**bad})["isError"]
    for q in ["{}", "[]", '{"color":"#ff0000","color":"#000000"}', '{"tolerance":NaN}']:
        assert main([str(p),"--measure-color-runs",q])==1
    with pytest.raises(SystemExit):
        main([str(p),"--measure-color-runs",json.dumps(QUERY),"--measure-color-runs",json.dumps(QUERY)])
    with pytest.raises(SystemExit):
        main([str(p),"--measure-color-runs",json.dumps(QUERY),"--crop","0","0","1","1"])
    assert main([str(p),"--measure-color-runs",json.dumps(QUERY),"--modules","stats"])==2
    assert main([str(p),"--measure-color-runs",json.dumps(QUERY),"--color-tolerance","1"])==2
    with pytest.raises(ValueError):
        run_color_query(p,QUERY|{"span":None})


def test_source_byte_cap_without_dimensions(tmp_path):
    p=tmp_path/"too-large.png"
    with p.open("wb") as fh:
        fh.truncate(32*1024*1024+1)
    out=measure_color_runs(p,**(QUERY|{"span":[0,1]}))
    assert out["status"]=="abstain" and out["reason"]=="source_bytes_cap"
    assert out["image_size"] is None and out["span"]==[0,1] and out["strips"]==[]
    jsonschema.validate(out,OUTPUT_SCHEMAS["measure_color_runs"])


def test_native_color_policy_palette_and_exif(tmp_path):
    palette=Image.new("P",(3,1))
    palette.putpalette([255,0,0,255,0,0,0,0,255]+[0]*759)
    palette.putdata([0,1,2]);p=tmp_path/"palette.png";palette.save(p,transparency=bytes([0,255,255]))
    assert measure_color_runs(p,"#ff0000",axis="rows",positions=[0])["strips"][0]["runs"]==[[1,2]]
    im=Image.new("RGB",(5,3),"red");exif=im.getexif();exif[274]=6
    p=tmp_path/"native.jpg";im.save(p,exif=exif)
    with Image.open(p) as decoded:
        color="#%02x%02x%02x"%decoded.getpixel((0,0))
    q=measure_color_runs(p,color,axis="rows",positions=[2])
    assert q["image_size"]==[5,3] and q["exif_applied"] is False
    assert q["strips"][0]["runs"]==[[0,5]]
