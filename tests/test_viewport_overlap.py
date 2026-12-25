import json
import os
import subprocess
import sys

import numpy as np
import pytest
from PIL import Image

from blindsight import extract, measure_viewport_overlap
from blindsight.viewport_overlap import render_viewport_overlap


def viewports(tmp_path, delta=230, sticky=False):
    # Distinct controlled pixels; the separately frozen benchmark contains
    # actual browser screenshots with independent scroll positions.
    rng = np.random.default_rng(9034)
    page = rng.integers(0, 256, (1000, 640, 3), dtype=np.uint8)
    a = page[:480].copy()
    b = page[delta:delta+480].copy()
    if sticky:
        top = rng.integers(0, 256, (64,640,3), dtype=np.uint8)
        side = rng.integers(0, 256, (480,64,3), dtype=np.uint8)
        a[:64] = top; b[:64] = top
        a[:,:64] = side; b[:,:64] = side
    ap, bp = tmp_path/"first.png", tmp_path/"second.png"
    Image.fromarray(a).save(ap); Image.fromarray(b).save(bp)
    return ap, bp, a, b


@pytest.mark.parametrize("sticky", [False, True])
def test_signed_displacement_and_evidence(tmp_path, sticky):
    ap,bp,a,b = viewports(tmp_path, sticky=sticky)
    d = measure_viewport_overlap(ap,bp)
    assert d == measure_viewport_overlap(ap,bp)
    assert d["status"] == "aligned" and d["offset"] == 230
    assert d["first_overlap"] == [0,230,640,480]
    assert d["second_overlap"] == [0,0,640,250]
    assert d["first_size"] == d["second_size"] == [640,480]
    assert d["coordinate_frame"] == "encoded-image-pixel-edges"
    assert d["matched_tiles"] >= 8 and d["eligible_tiles"] >= d["matched_tiles"]
    assert d["informative_tiles"] == d["eligible_tiles"] + d["excluded_fixed_tiles"]
    if sticky:
        assert d["excluded_fixed_tiles"] > 0
    for sample in d["sample_tiles"]:
        x,y,x1,y1 = sample["first"]
        xx,yy,xx1,yy1 = sample["second"]
        assert x==xx and x1==xx1 and y-yy==230 and y1-yy1==230
        err=np.abs(a[y:y1,x:x1].astype(np.int16)-b[yy:yy1,xx:xx1].astype(np.int16))
        assert sample["mean_rgb_error"] == float(err.mean())
        assert sample["fraction_error_gt24"] == float((err.max(axis=2)>24).mean())
    reverse=measure_viewport_overlap(bp,ap)
    assert reverse["status"]=="aligned" and reverse["offset"]==-230
    assert reverse["first_overlap"]==d["second_overlap"] and reverse["second_overlap"]==d["first_overlap"]
    assert extract(ap,modules=["stats"]).get("viewport_overlap") is None


def test_identity_and_no_overlap(tmp_path):
    ap,bp,a,b=viewports(tmp_path)
    identity=measure_viewport_overlap(ap,ap)
    assert identity["status"]=="identical_raster" and "offset" not in identity
    assert identity["reason"]=="no_displacement_claim"
    unrelated=tmp_path/"unrelated.png"
    Image.fromarray(np.random.default_rng(643).integers(0,256,a.shape,dtype=np.uint8)).save(unrelated)
    result=measure_viewport_overlap(ap,unrelated)
    assert result["status"]=="abstain" and "offset" not in result
    blank_a=tmp_path/"blank-a.png";blank_b=tmp_path/"blank-b.png"
    Image.new("RGB",(390,480),"white").save(blank_a)
    Image.new("RGB",(390,480),"gray").save(blank_b)
    assert measure_viewport_overlap(blank_a,blank_b)["status"]=="abstain"


def test_repeated_pattern_is_ambiguous(tmp_path):
    band=np.random.default_rng(11).integers(0,256,(80,640,3),dtype=np.uint8)
    page=np.tile(band,(10,1,1))
    ap,bp=tmp_path/"a.png",tmp_path/"b.png"
    Image.fromarray(page[:480]).save(ap)
    Image.fromarray(page[30:510]).save(bp)
    d=measure_viewport_overlap(ap,bp)
    assert d["status"]=="abstain" and d["reason"]=="ambiguous_offsets"
    assert len(d["competing_offsets"])>1 and "offset" not in d


def test_input_limits_and_local_files(tmp_path):
    ap,bp,_,_=viewports(tmp_path)
    small=tmp_path/"small.png";Image.new("RGB",(100,200)).save(small)
    assert measure_viewport_overlap(small,small)["reason"]=="input_cap"
    assert measure_viewport_overlap(ap,small)["reason"]=="different_dimensions"
    huge=tmp_path/"huge.png";Image.new("RGB",(1601,200)).save(huge)
    assert measure_viewport_overlap(huge,huge)["reason"]=="input_cap"
    alpha=tmp_path/"alpha.png";Image.new("RGBA",(640,480),(1,2,3,0)).save(alpha)
    assert measure_viewport_overlap(ap,alpha)["reason"]=="nonopaque_image"
    anim=tmp_path/"animated.gif"
    Image.open(ap).save(anim,save_all=True,append_images=[Image.open(bp)],duration=50)
    assert measure_viewport_overlap(ap,anim)["reason"]=="animated_image"
    with pytest.raises(FileNotFoundError):measure_viewport_overlap("https://example.invalid/not-fetched",ap)
    with pytest.raises(ValueError):measure_viewport_overlap(tmp_path,ap)
    if hasattr(os,"mkfifo"):
        fifo=tmp_path/"fifo";os.mkfifo(fifo)
        with pytest.raises(ValueError):measure_viewport_overlap(fifo,ap)


def test_proposal_cap_does_not_verify(monkeypatch, tmp_path):
    from blindsight import viewport_overlap as mod
    ap,bp,_,_=viewports(tmp_path)
    monkeypatch.setattr(mod,"_propose",lambda *args:({i:2 for i in range(1,34)},48,0))
    def fail(*args):raise AssertionError("candidate cap must precede verification")
    monkeypatch.setattr(mod,"_verify",fail)
    d=measure_viewport_overlap(ap,bp)
    assert d["reason"]=="candidate_cap" and d["candidate_count"]==33
    assert "offset" not in d


def test_cli_mcp_equal_python(tmp_path):
    ap,bp,_,_=viewports(tmp_path,sticky=True)
    d=measure_viewport_overlap(ap,bp)
    cli=[sys.executable,"-m","blindsight.cli",str(ap),"--overlap-with",str(bp)]
    assert json.loads(subprocess.check_output(cli+["-f","json"]))==d
    assert subprocess.check_output(cli).decode().strip()==render_viewport_overlap(d)
    rejected=subprocess.run(cli+["-m","ocr"],capture_output=True)
    assert rejected.returncode==2 and b"does not accept extraction options" in rejected.stderr
    for fmt in ("text","json"):
        req={"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"measure_viewport_overlap","arguments":{"first":str(ap),"second":str(bp),"format":fmt}}}
        r=json.loads(subprocess.check_output([sys.executable,"-m","blindsight.mcp_server"],input=(json.dumps(req)+"\n").encode()))
        got=r["result"]["content"][0]["text"]
        assert (json.loads(got)==d if fmt=="json" else got==render_viewport_overlap(d))
