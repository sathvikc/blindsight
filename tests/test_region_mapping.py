"""Composition tests: no detector changes, independent arithmetic and bounds."""
from __future__ import annotations

import copy
from fractions import Fraction
import io
import json
import math
from pathlib import Path
import random

import jsonschema
import pytest
from PIL import Image

from blindsight import map_region, mcp_server
from blindsight.cli import main
from blindsight.mcp_schemas import OUTPUT_SCHEMAS


def location(matrix=None, query=(128, 64), reference=(512, 256),
             query_working=None, reference_working=None):
    matrix = matrix or [[.25, 0, .25], [0, .25, .125]]
    return {"status": "mapped", "method": "sift_similarity_pixel_check",
            "coordinate_frame": "encoded-image-normalized", "exif_applied": False,
            "query_size": list(query), "reference_size": list(reference),
            "query_working_size": list(query_working or query),
            "reference_working_size": list(reference_working or reference),
            "query_to_reference": matrix,
            "reference_quad": [[round(a*x+b*y+c, 8) for a,b,c in matrix]
                               for x,y in ((0,0),(1,0),(1,1),(0,1))],
            "evidence": {"median_residual_reference_working_px": .12,
                         "max_residual_reference_working_px": .8}}


def _corners(box):
    x,y,X,Y=box
    return ((x,y),(X,y),(X,Y),(x,Y))


def _exact_quad(matrix, region, inverse=False):
    a,b,t,c,d,u=map(Fraction, [*matrix[0],*matrix[1]])
    answer=[]
    for x,y in _corners(region):
        x,y=Fraction(x),Fraction(y)
        if inverse:
            x,y=(d*(x-t)-b*(y-u))/(a*d-b*c),(-c*(x-t)+a*(y-u))/(a*d-b*c)
        else:
            x,y=a*x+b*y+t,c*x+d*y+u
        answer.append([float(x),float(y)])
    return answer


def _assert_encloses(result):
    assert result["status"] == "mapped"
    w,h=result["target_size"]
    edges=result["target_box_pixels"]
    for x,y in result["target_quad"]:
        assert Fraction(edges[0],w) <= Fraction(x) <= Fraction(edges[2],w)
        assert Fraction(edges[1],h) <= Fraction(y) <= Fraction(edges[3],h)
    expected=[math.floor(min(Fraction(p[0]) for p in result["target_quad"])*w),
              math.floor(min(Fraction(p[1]) for p in result["target_quad"])*h),
              math.ceil(max(Fraction(p[0]) for p in result["target_quad"])*w),
              math.ceil(max(Fraction(p[1]) for p in result["target_quad"])*h)]
    assert edges == expected
    args=result["inspect_region"]
    assert [round(args[k]*n) for k,n in zip(("x0","y0","x1","y1"),(w,h,w,h))] == edges
    jsonschema.validate(result, OUTPUT_SCHEMAS["map_region"])


def test_exact_translation_and_inverse():
    loc=location()
    source=[.25,.25,.75,.75]
    result=map_region(loc,source)
    assert result["target_quad"] == [[.3125,.1875],[.4375,.1875],[.4375,.3125],[.3125,.3125]]
    assert result["target_box_pixels"] == [160,48,224,80]
    assert result["source_bbox"] == source
    _assert_encloses(result)
    reverse=map_region(loc,result["target_bbox"],direction="reference_to_query")
    assert reverse["target_bbox"] == source
    assert reverse["target_box_pixels"] == [32,16,96,48]
    _assert_encloses(reverse)


def test_rotated_enclosure_not_polygon_and_crop_local():
    loc=location([[.2,-.075,.25],[.3,.2,.125]])
    crop={"original_width":128,"original_height":64,"box_pixels":[16,8,112,56],
          "coordinate_frame":"crop-local-encoded","exif_applied":False}
    result=map_region(loc,[.25,.25,.75,.75],crop=crop)
    assert result["source_bbox"] == [.3125,.3125,.6875,.6875]
    expected=_exact_quad(loc["query_to_reference"],result["source_bbox"])
    assert all(abs(a-b)<1e-12 for p,q in zip(result["target_quad"],expected) for a,b in zip(p,q))
    x,y,X,Y=result["target_bbox"]
    polygon_area=abs(sum(p[0]*q[1]-p[1]*q[0] for p,q in zip(result["target_quad"],result["target_quad"][1:]+result["target_quad"][:1])))/2
    assert polygon_area < (X-x)*(Y-y)
    _assert_encloses(result)
    assert map_region({"status":"compared","location":loc},result["source_bbox"]) == result
    descriptor={"width":96,"height":48,"region":crop,"modules":{}}
    assert map_region(loc,[.25,.25,.75,.75],crop=descriptor) == result


def test_seeded_similarity_geometry():
    rng=random.Random(31415)
    for _ in range(120):
        qw,qh=rng.randrange(160,500),rng.randrange(120,400)
        rw,rh=rng.randrange(650,1200),rng.randrange(550,1200)
        angle=rng.uniform(-.2,.2);scale=rng.uniform(.55,.75)
        a,b=math.cos(angle)*scale, -math.sin(angle)*scale
        c,d=-b,a
        matrix=[[round(a*qw/rw,10),round(b*qh/rw,10),.25],
                [round(c*qw/rh,10),round(d*qh/rh,10),.25]]
        loc=location(matrix,(qw,qh),(rw,rh))
        region=[.2,.25,.7,.75]
        result=map_region(loc,region)
        assert result["status"] == "mapped"
        expected=_exact_quad(matrix,region)
        assert all(abs(a-b)<1e-12 for p,q in zip(result["target_quad"],expected) for a,b in zip(p,q))
        _assert_encloses(result)
        # A small axis-aligned reference rectangle around the mapped center
        # lies completely within the query polygon for all frozen cases.
        x,y=[sum(p[i] for p in result["target_quad"])/4 for i in (0,1)]
        target=[x-.01,y-.01,x+.01,y+.01]
        inv=map_region(loc,target,direction="reference_to_query")
        assert inv["status"]=="mapped"
        expected=_exact_quad(matrix,target,inverse=True)
        assert all(abs(a-b)<1e-12 for p,q in zip(inv["target_quad"],expected) for a,b in zip(p,q))
        _assert_encloses(inv)


@pytest.mark.parametrize("change,reason",[
    ({"status":"abstain","reason":"exact_duplicate_placement"},"location_not_mapped"),
    ({"coordinate_frame":"display-image-normalized"},"unsupported_coordinate_frame"),
    ({"exif_applied":True},"unsupported_coordinate_frame"),
    ({"method":"other"},"unsupported_location_method"),
    ({"query_source_frame":{"decoder_frame_index":0}},"unsupported_source_frame"),
    ({"query_source_frame":None},"unsupported_source_frame"),
    ({"reference_source_frame":{"animation_status":"unknown"}},"unsupported_source_frame"),
])
def test_unsupported_evidence_abstains(change,reason):
    loc=location()|change
    result=map_region(loc,[.1,.2,.6,.7])
    assert result["status"]=="abstain" and result["reason"]==reason
    assert "inspect_region" not in result
    jsonschema.validate(result, OUTPUT_SCHEMAS["map_region"])


@pytest.mark.parametrize("change",[
    {"query_size":[True,64]}, {"reference_size":[0,256]}, {"query_working_size":[100,64]},
    {"query_to_reference":[[float("nan"),0,0],[0,1,0]]},
    {"query_to_reference":[[1,2],[3,4]]}, {"reference_quad":[[0,0]]*4},
    {"evidence":{"median_residual_reference_working_px":2,"max_residual_reference_working_px":1}},
    {"evidence":{}}, {"status":"invented"}, {"reason":"competing_placement"},
    {"exact_duplicate_boxes":[[0,0,1,1],[2,2,3,3]]},
])
def test_malformed_evidence_errors(change):
    with pytest.raises(ValueError):
        map_region(location()|change,[.1,.2,.6,.7])


@pytest.mark.parametrize("matrix",[
    [[.25,0,.25],[0,0,.125]], [[-.25,0,.5],[0,.25,.125]],
    [[.25,.1,.25],[0,.25,.125]], [[.25,0,.25],[0,.5,.125]],
])
def test_not_similarity_errors(matrix):
    with pytest.raises(ValueError,match="similarity"):
        map_region(location(matrix),[.1,.2,.6,.7])


def test_outside_and_small_crop():
    assert map_region(location(),[0,0,.1,.1],direction="reference_to_query")["reason"]=="target_region_outside_image"
    assert map_region(location([[.25,0,.9],[0,.25,.125]]),[.9,.25,1,.75])["reason"]=="target_region_outside_image"
    assert map_region(location(),[.01,.01,.01001,.01001])["reason"]=="target_crop_too_small"
    assert map_region({"status":"abstain","location":location()},[.1,.2,.6,.7])["reason"]=="comparison_not_supported"
    for value in ([0,0,1,False],[0,0,2,1],[0,0,1,float("inf")],[.3,0,.1,1]):
        with pytest.raises(ValueError):map_region(location(),value)


def test_crop_inconsistencies_and_no_redecode(monkeypatch):
    crop={"original_width":128,"original_height":64,"box_pixels":[16,8,112,56],
          "coordinate_frame":"crop-local-encoded","exif_applied":False}
    region=[.25,.25,.75,.75]
    for invalid in (crop|{"original_width":129},crop|{"coordinate_frame":"crop-local-display"},
                    crop|{"box_pixels":[0,0,129,64]},crop|{"box_pixels":[0,0,True,64]},crop|{"box_pixels":[0,0,3,3]},
                    {"width":95,"height":48,"region":crop},
                    {"width":96,"height":48,"region":crop,"source_frame":{"decoder_frame_index":0}}):
        with pytest.raises(ValueError):map_region(location(),region,crop=invalid)
    monkeypatch.setattr(Image,"open",lambda *a,**k: pytest.fail("mapping must not decode"))
    _assert_encloses(map_region(location(),region,crop=crop))


def _exchange(version,*calls):
    messages=[{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":version}},
              {"jsonrpc":"2.0","method":"notifications/initialized"},
              *[{"jsonrpc":"2.0","id":i,"method":"tools/call","params":{"name":name,"arguments":args}}
                for i,(name,args) in enumerate(calls,2)]]
    output=io.StringIO()
    mcp_server.serve(io.StringIO("".join(json.dumps(m)+"\n" for m in messages)),output)
    return [json.loads(line)["result"] for line in output.getvalue().splitlines()][1:]


@pytest.mark.parametrize("version",["2025-06-18","2025-03-26","2024-11-05"])
def test_mcp_and_actual_target_crop(version,tmp_path,monkeypatch):
    monkeypatch.setattr(mcp_server,"_JSON_ONLY",True)
    args={"location":location([[.2,-.075,.25],[.3,.2,.125]]),
          "region":[.25,.25,.75,.75],"format":"json"}
    data=map_region(args["location"],args["region"])
    response=_exchange(version,("map_region",args))[0]
    assert not response["isError"] and json.loads(response["content"][0]["text"])==data
    if version=="2025-06-18":
        assert response["structuredContent"]==data
    else:
        assert "structuredContent" not in response
    image=tmp_path/"target.png";Image.new("RGB",(512,256),"white").save(image)
    crop=_exchange(version,("inspect_region",{"source":str(image),"modules":["stats"],"format":"json",
                                             **data["inspect_region"]}))[0]
    descriptor=json.loads(crop["content"][0]["text"])
    assert descriptor["region"]["box_pixels"]==data["target_box_pixels"]
    assert descriptor["region"]["coordinate_frame"]=="crop-local-encoded"
    result=_exchange(version,("map_region",args|{"region":[2,0,3,1]}))[0]
    assert result["isError"] and "structuredContent" not in result


def test_cli_saved_json(tmp_path,capsys):
    p=tmp_path/"location.json";p.write_text(json.dumps(location()))
    assert main([str(p),"--map-region",".25",".25",".75",".75","-f","json"])==0
    assert json.loads(capsys.readouterr().out)==map_region(location(),[.25,.25,.75,.75])
    assert main([str(p),"--map-direction","reference_to_query"])==2
    assert main([str(p),"--map-region","0","0","1","1","--modules","stats"])==2
    p.write_text("not json")
    assert main([str(p),"--map-region","0","0","1","1"])==1


def test_resized_working_geometry_and_outward_float_edge():
    q=(1801,903);r=(2500,1601);qw,qh=(1200,602);rw,rh=(1200,768)
    angle=.1;scale=.6;a=math.cos(angle)*scale;b=-math.sin(angle)*scale
    matrix=[[round(a*qw/rw,10),round(b*qh/rw,10),.3],
            [round(-b*qw/rh,10),round(a*qh/rh,10),.2]]
    loc=location(matrix,q,r,(qw,qh),(rw,rh))
    result=map_region(loc,[.2,.2,.8,.8])
    assert result["target_size"]==list(r)
    _assert_encloses(result)
    # Binary float .1 is slightly above exact one tenth. Multiplication
    # rounds to 100.0; the rational enclosure retains the represented edge.
    loc=location([[.1,0,0],[0,.1,0]],(100,100),(1000,1000))
    result=map_region(loc,[0,0,1,1])
    assert result["target_box_pixels"]==[0,0,101,101]
    _assert_encloses(result)


def test_cli_mapping_json_size_cap(tmp_path,capsys):
    p=tmp_path/"oversized.json"
    with p.open("wb") as f:f.truncate(8*1024*1024+1)
    assert main([str(p),"--map-region","0","0","1","1"])==1
    assert "8 MiB" in capsys.readouterr().err


def _actual_native_crop(tmp_path, code, *, coordinate_frame="native"):
    path = tmp_path / f"source-{code}.jpg"
    image = Image.new("RGB", (128, 64), "white")
    exif = Image.Exif()
    if code is not None:
        exif[274] = code
    image.save(path, exif=exif)
    reply = _exchange("2025-06-18", ("inspect_region", {
        "source": str(path), "modules": ["stats"], "format": "json",
        "coordinate_frame": coordinate_frame, "x0": .125, "y0": .125, "x1": .875, "y1": .875,
    }))[0]
    assert not reply["isError"], reply
    return json.loads(reply["content"][0]["text"])


@pytest.mark.parametrize("code", [None, 1, 2, 5, 6, 8, 9])
def test_actual_native_crop_orientation_contract(tmp_path, code):
    crop = _actual_native_crop(tmp_path, code)
    region = [.25, .25, .75, .75]
    loc = location()
    expected = map_region(loc, region, crop=crop["region"])
    assert map_region(loc, region, crop=crop) == expected
    if code is None:
        assert "source_orientation" not in crop
        assert map_region(loc, region, crop=crop | {"source_orientation": None}) == expected
    else:
        orientation = crop["source_orientation"]
        assert orientation["encoded_size"] == orientation["decoded_size"] == [128, 64]
        assert orientation["exif_applied"] is False
        assert orientation["valid"] is (code <= 8)
        if code in (5, 6, 8):
            assert orientation["display_size"] == [64, 128]
        elif code == 9:
            assert orientation["display_size"] is None and orientation["transform"] is None
    _assert_encloses(expected)


def test_actual_tagged_crop_rejects_peer_contradictions(tmp_path, capsys, monkeypatch):
    crop = _actual_native_crop(tmp_path, 6)
    orientation = crop["source_orientation"]
    loc = location()
    region = [.25, .25, .75, .75]
    assert map_region(loc, region, crop=crop)["status"] == "mapped"
    invalid = [
        orientation | {"encoded_size": [5, 5]}, orientation | {"decoded_size": [5, 5]},
        orientation | {"requested_frame": "display"}, orientation | {"analyzed_size": [5, 5]},
        orientation | {"applied_by": "blindsight"},
        orientation | {"requested_frame": "native"}, orientation | {"analyzed_size": [128, 64]},
        orientation | {"applied_by": "none"}, orientation | {"encoded_size": [True, 64]},
        orientation | {"code": True}, orientation | {"code": 8}, orientation | {"valid": False},
        orientation | {"transform": "identity"}, orientation | {"display_size": [128, 64]},
        orientation | {"display_size": None}, orientation | {"valid": None},
        orientation | {"coordinate_frame": "display-image-normalized"},
        orientation | {"exif_applied": True}, {}, "not orientation metadata",
    ]
    invalid.extend({k:v for k,v in orientation.items() if k!=removed}
                   for removed in orientation)
    saved_location = tmp_path/"location.json"
    saved_location.write_text(json.dumps(loc))
    saved_crop = tmp_path/"crop.json"
    monkeypatch.setattr(mcp_server, "_JSON_ONLY", True)
    for changed in invalid:
        bad = crop | {"source_orientation": changed}
        with pytest.raises(ValueError):
            map_region(loc, region, crop=bad)
        saved_crop.write_text(json.dumps(bad))
        assert main([str(saved_location), "--map-region", *map(str, region),
                     "--map-crop", str(saved_crop), "-f", "json"]) == 1
        assert "error: could not map region" in capsys.readouterr().err
        for version in ("2024-11-05", "2025-03-26", "2025-06-18"):
            reply = _exchange(version, ("map_region", {
                "location": loc, "region": region, "crop": bad, "format": "json",
            }))[0]
            assert reply["isError"] and "structuredContent" not in reply


@pytest.mark.parametrize("code", [None, 1, 6])
def test_actual_display_crop_refused_even_without_applied_transform(tmp_path, code):
    crop = _actual_native_crop(tmp_path, code, coordinate_frame="display")
    assert crop["region"]["coordinate_frame"] == "crop-local-display"
    with pytest.raises(ValueError):
        map_region(location(), [.25, .25, .75, .75], crop=crop)
