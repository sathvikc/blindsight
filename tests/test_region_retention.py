"""Coverage is an estimated geometric relation, never a pixel-content verdict."""
from __future__ import annotations

import copy
import json
import math
import random

import cv2
import jsonschema
import numpy as np
import pytest

from blindsight import measure_region_retention, map_region, mcp_server
from blindsight.cli import main
from blindsight.mcp_schemas import OUTPUT_SCHEMAS
from test_region_mapping import location, _exchange

SCHEMA = OUTPUT_SCHEMAS["measure_region_retention"]


def result(loc, roi, **kw):
    r = measure_region_retention(loc, roi, **kw)
    jsonschema.validate(r, SCHEMA)
    assert r["region_pixel_agreement"] == "not_measured"
    if "estimated_visible_fraction" in r:
        lo,hi = r["guarded_fraction_interval"]
        assert 0 <= lo <= r["estimated_visible_fraction"] <= hi <= 1
    return r


@pytest.mark.parametrize("roi,status,fraction",[
    ([.30,.15,.45,.30],"fully_retained",1),
    ([.375,.20,.625,.30],"partial",.5),
    ([.75,.75,.90,.90],"outside",0),
    ([.5,.20,.625,.30],"indeterminate",0),  # exact edge contact
    ([.25,.125,.5,.375],"indeterminate",1), # exact boundary full
])
def test_analytic_retention(roi,status,fraction):
    r = result(location(),roi)
    assert r["status"] == status
    assert r["estimated_visible_fraction"] == fraction
    if fraction == 0:
        assert not r["visible_query_polygon"]
    if status == "outside":
        assert r["guarded_fraction_interval"] == [0,0]
    if status == "fully_retained":
        assert r["guarded_fraction_interval"] == [1,1]


def test_partial_explains_reverse_mapper_refusal():
    loc = location()
    roi = [.375,.20,.625,.30]
    assert map_region(loc,roi,direction="reference_to_query")["status"] == "abstain"
    ret = result(loc,roi)
    assert ret["visible_query_polygon"] == [[.5,.30000000000000004],[1,.30000000000000004],
                                            [1,.7],[.5,.7]]
    comparison = {"status":"compared","location":loc}
    assert result(comparison,roi) == ret


def test_reference_crop_and_orientation_validation():
    base=location()
    crop={"original_width":512,"original_height":256,"box_pixels":[128,32,256,96],
          "coordinate_frame":"crop-local-encoded","exif_applied":False}
    assert result(base,[.2,.2,.8,.8],crop=crop) == result(base,[.3,.175,.45,.325])
    for patch in ({"original_width":513},{"exif_applied":True},{"coordinate_frame":"crop-local-display"}):
        with pytest.raises(ValueError):
            result(base,[0,0,1,1],crop=crop|patch)
    descriptor={"width":128,"height":64,"region":crop,
        "source_orientation":{"coordinate_frame":"encoded-image-normalized","exif_applied":False,
          "encoded_size":[512,256],"decoded_size":[512,256],"code":6,"valid":True,
          "transform":"rotate_90_cw","display_size":[256,512]}}
    from blindsight.context import _EXIF_TRANSFORMS
    descriptor["source_orientation"]["transform"]=_EXIF_TRANSFORMS[6]
    assert result(base,[.2,.2,.8,.8],crop=descriptor)==result(base,[.2,.2,.8,.8],crop=crop)
    descriptor["source_orientation"]["decoded_size"]=[5,5]
    with pytest.raises(ValueError):
        result(base,[.2,.2,.8,.8],crop=descriptor)


@pytest.mark.parametrize("loc,reason",[
    ({"status":"abstain","reason":"competing_placement"},"location_not_mapped"),
    ({"status":"abstain","location":location()},"comparison_not_supported"),
    (location()|{"coordinate_frame":"display-image-normalized"},"unsupported_coordinate_frame"),
    (location()|{"method":"unrecognized"},"unsupported_location_method"),
    (location()|{"query_source_frame":{}},"unsupported_source_frame"),
])
def test_indeterminate_never_looks_outside(loc,reason):
    r = result(loc,[.2,.2,.3,.3])
    assert r["status"] == "indeterminate" and r["reason"] == reason
    assert "estimated_visible_fraction" not in r


@pytest.mark.parametrize("patch",[
    {"reason":"competing_placement"},{"exact_duplicate_boxes":[]},
    {"query_size":[True,64]},{"query_working_size":[129,64]},
    {"reference_quad":[[0,0]]*4},
    {"query_to_reference":[[float("nan"),0,.25],[0,.25,.125]]},
    {"evidence":{"median_residual_reference_working_px":2,"max_residual_reference_working_px":1}},
])
def test_contradictions_error(patch):
    with pytest.raises(ValueError):
        result(location()|patch,[.2,.2,.3,.3])


@pytest.mark.parametrize("roi",[
    [0,0,0,1],[0,0,1.1,1],[False,0,1,1],[0,0,float("inf"),1],[0,0,1],
])
def test_invalid_regions(roi):
    with pytest.raises(ValueError):
        result(location(),roi)


def test_large_guard_can_decline_otherwise_full():
    loc=location()
    loc["evidence"]["max_residual_reference_working_px"]=200
    r=result(loc,[.3,.2,.4,.3])
    assert r["estimated_visible_fraction"] == 1
    assert r["status"] == "indeterminate"
    assert r["guard_reference_working_px"] == 200


def test_tiny_regions_exact_and_near_edge():
    # Fraction arithmetic retains tiny positive areas which ordinary floating
    # point shoelace subtraction would cancel.
    q=[.25,.25,math.nextafter(.25,1),math.nextafter(.25,1)]
    r=result(location(),q)
    assert r["estimated_visible_fraction"]==1 and r["status"]=="indeterminate"
    r=result(location(),[.5-math.ulp(.5)/2,.2,.51,.3])
    assert 0 < r["estimated_visible_fraction"] < 1 and r["status"]=="indeterminate"


def test_rotated_independent_polygon_oracle():
    rng=random.Random(40419)
    for _ in range(150):
        # Native / working axes differ by rounding; normalize the working
        # similarity exactly like the existing locator.
        q=(137,81);ref=(800,517)
        angle=rng.uniform(-.6,.6);scale=rng.uniform(.7,1.8)
        a=scale*math.cos(angle);b=scale*math.sin(angle)
        mat=[[round(a*q[0]/ref[0],10),round(-b*q[1]/ref[0],10),.3],
             [round(b*q[0]/ref[1],10),round(a*q[1]/ref[1],10),.25]]
        loc=location(mat,q,ref)
        x0,y0=rng.uniform(.1,.55),rng.uniform(.1,.55)
        box=[x0,y0,x0+rng.uniform(.03,.2),y0+rng.uniform(.03,.2)]
        r=result(loc,box)
        qpoly=cv2.transform(np.array([[[0,0],[1,0],[1,1],[0,1]]],np.float64),np.array(mat))[0]
        l,t,h,b=box
        area,_=cv2.intersectConvexConvex(qpoly.astype(np.float32),np.array([[l,t],[h,t],[h,b],[l,b]],np.float32))
        expected=max(0.,min(1.,area/((h-l)*(b-t))))
        assert r["estimated_visible_fraction"] == pytest.approx(expected,abs=3e-6)
        assert len(r["visible_query_polygon"])<=8
        assert all(0<=v<=1 for xy in r["visible_query_polygon"] for v in xy)


@pytest.mark.parametrize("version",["2025-06-18","2025-03-26","2024-11-05"])
def test_protocol_parity_and_strict_errors(version,monkeypatch):
    monkeypatch.setattr(mcp_server,"_JSON_ONLY",True)
    args={"location":location(),"region":[.375,.20,.625,.30],"format":"json"}
    expected=result(args["location"],args["region"])
    reply=_exchange(version,("measure_region_retention",args))[0]
    assert not reply["isError"] and json.loads(reply["content"][0]["text"])==expected
    if version=="2025-06-18": assert reply["structuredContent"]==expected
    else: assert "structuredContent" not in reply
    bad=_exchange(version,("measure_region_retention",args|{"direction":"query_to_reference"}))[0]
    assert bad["isError"] and "structuredContent" not in bad


def test_cli_and_text(tmp_path,capsys):
    path=tmp_path/"loc.json"
    path.write_text(json.dumps(location()))
    args=[str(path),"--measure-retention",".375",".2",".625",".3"]
    assert main(args+["-f","json"])==0
    assert json.loads(capsys.readouterr().out)==result(location(),[.375,.2,.625,.3])
    assert main(args)==0
    assert "pixel agreement: not measured" in capsys.readouterr().out
    assert main(args+["--map-direction","reference_to_query"])==2
    assert main(args+["--modules","stats"])==2
    path.write_text("not JSON")
    assert main(args)==1
