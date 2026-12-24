"""Localized change comparison is optional, bounded and not an authenticity claim."""
from __future__ import annotations

import json
import os
import subprocess
import sys

import cv2
import numpy as np
from PIL import Image
import pytest

from blindsight import compare_images, locate_image, extract
from blindsight.image_changes import render_changes


def textured(seed=155,w=960,h=640):
    rng=np.random.default_rng(seed)
    coarse=rng.integers(20,235,(h//4,w//4,3),np.uint8)
    return cv2.resize(coarse,(w,h),interpolation=cv2.INTER_CUBIC)


def transformed(ref,angle=16):
    h,w=ref.shape[:2];qw,qh=510,350
    M=cv2.getRotationMatrix2D((0,0),angle,1.15)
    M[:,2]=[w/2,h/2]-M[:,:2]@[(qw-1)/2,(qh-1)/2]
    return cv2.warpAffine(ref,M,(qw,qh),flags=cv2.INTER_LINEAR|cv2.WARP_INVERSE_MAP)


def save(path,rgb,quality=54):
    im=Image.fromarray(rgb)
    if path.suffix==".jpg":
        im.save(path,quality=quality,subsampling=2)
    else:
        im.save(path)
    return path


@pytest.mark.parametrize("angle,suffix",[(16,".png"),(0,".jpg"),(-19,".png")])
def test_localized_opaque_change_and_unchanged_controls(tmp_path,angle,suffix):
    ref=textured(); q=transformed(ref,angle)
    rp=save(tmp_path/"reference.png",ref)
    clean=save(tmp_path/("clean"+suffix),q)
    unchanged=compare_images(clean,rp)
    assert unchanged["status"]=="compared",unchanged
    assert unchanged["region_count"]==0
    assert unchanged["location"]["evidence"]["pixels"]["excluded_fraction"]==0
    q[120:179,210:297]=[18,29,10]
    qp=save(tmp_path/("edit"+suffix),q)
    result=compare_images(qp,rp)
    assert result["status"]=="compared",result
    assert result==compare_images(qp,rp)
    assert result["region_count"]==1 and not result["regions_truncated"]
    assert result["location"]["method"]=="sift_similarity_bounded_change_check"
    x0,y0,x1,y1=np.asarray(result["regions"][0]["query_bbox"])*[510,350,510,350]
    # The box contains a connected smoothed residual, not the exact edited
    # pixel mask. JPEG ringing can enlarge it; compare area overlap.
    intersection=max(0,min(x1,297)-max(x0,210))*max(0,min(y1,179)-max(y0,120))
    union=(x1-x0)*(y1-y0)+87*59-intersection
    # In this deliberately noisy JPEG sample the box includes a visible
    # residual halo (about 0.66 IoU), not a pixel-exact edit boundary.
    assert intersection/union>=.60
    assert result["regions"][0]["witness"]["local_rgb_residual"]>=19
    assert result["regions"][0]["core_pixels"]<=result["regions"][0]["sampled_pixels"]
    assert result["location"]["evidence"]["pixels"]["excluded_fraction"]<=.075
    assert "not their cause" in render_changes(result)
    # The strict locator can tolerate some small edits; don't claim it
    # detects or rejects every change. Existing 101-pair exact parity is
    # independently checked against the frozen 0.11.0 archive.
    strict=locate_image(qp,rp)
    assert strict["method"]=="sift_similarity_pixel_check"
    if strict["status"]=="mapped":
        assert strict["query_to_reference"]==result["location"]["query_to_reference"]


def test_two_regions_and_subtle_limit(tmp_path):
    ref=textured(156)
    q=transformed(ref,0)
    rp=save(tmp_path/"reference.png",ref)
    subtle=np.clip(q.astype(np.int16)+0,0,255).astype(np.uint8)
    subtle[90:148,70:150]=np.clip(subtle[90:148,70:150].astype(np.int16)+9,0,255)
    low=compare_images(save(tmp_path/"subtle.png",subtle),rp)
    assert low["status"]=="compared" and not low["regions"]
    # Explicitly expose the known sensitivity limit, not an equality result.
    assert "proof of unchanged content" in render_changes(low)
    q[55:98,90:157]=[20,25,30]
    q[250:293,350:417]=[227,230,238]
    got=compare_images(save(tmp_path/"two.png",q),rp)
    assert got["status"]=="compared" and got["region_count"]==2,got


def test_ambiguous_duplicate_and_unrelated_abstain(tmp_path):
    tile=textured(144,w=330,h=230)
    ref=np.full((600,900,3),242,np.uint8)
    ref[20:250,30:360]=tile;ref[345:575,545:875]=tile
    # A small patch difference cannot authorize selecting one of two copies.
    tile[100:135,120:160]=[10,20,30]
    q=save(tmp_path/"query.png",tile)
    refp=save(tmp_path/"two.png",ref)
    got=compare_images(q,refp)
    assert got["status"]=="abstain" and "regions" not in got,got
    otherp=save(tmp_path/"other.png",textured(169))
    assert compare_images(q,otherp)["status"]=="abstain"


def test_component_work_and_output_are_capped():
    from blindsight.image_changes import _residual
    reference=np.full((1000,1000,3),245,np.uint8)
    query=reference.copy()
    for y in range(35,935,135):
        for x in range(35,935,135):
            query[y:y+53,x:x+53]=20
    result,reason=_residual(query,reference,np.array([[1,0,0],[0,1,0]],float))
    assert reason is None
    assert result["region_count"]==49
    assert len(result["regions"])==32 and result["regions_truncated"]


def test_local_input_boundary(tmp_path):
    rp=save(tmp_path/"r.png",textured())
    with pytest.raises(ValueError,match="existing local image file"):
        compare_images("https://example.invalid/no-network",rp)
    with pytest.raises(ValueError,match="existing local image file"):
        compare_images(tmp_path/"missing.png",rp)
    if hasattr(os,"mkfifo"):
        fifo=tmp_path/"fifo"
        os.mkfifo(fifo)
        with pytest.raises(ValueError,match="existing local image file"):
            compare_images(fifo,rp)


def test_cli_mcp_and_default_extraction(tmp_path):
    ref=textured(159); q=transformed(ref,0)
    q[100:152,190:270]=[15,25,30]
    rp=save(tmp_path/"reference.png",ref);qp=save(tmp_path/"edit.png",q)
    result=compare_images(qp,rp)
    assert result["status"]=="compared"
    text=render_changes(result)
    for fmt in ("json","text"):
        output=subprocess.check_output([sys.executable,"-m","blindsight",str(qp),"--compare-to",str(rp),"-f",fmt],text=True)
        assert json.loads(output)==result if fmt=="json" else output.rstrip()==text
    p=subprocess.run([sys.executable,"-m","blindsight",str(qp),"--compare-to",str(rp),"-m","colors"],capture_output=True,text=True)
    assert p.returncode==2
    p=subprocess.run([sys.executable,"-m","blindsight",str(qp),"--compare-to",str(rp),"--locate-in",str(rp)],capture_output=True,text=True)
    assert p.returncode==2
    def call(i,query,fmt):
        return {"jsonrpc":"2.0","id":i,"method":"tools/call","params":{"name":"compare_images",
                "arguments":{"query":str(query),"reference":str(rp),"format":fmt}}}
    calls=[call(1,qp,"json"),call(2,qp,"text"),call(3,"https://example.invalid/fail","json"),
           {"jsonrpc":"2.0","id":4,"method":"ping"}]
    p=subprocess.run([sys.executable,"-m","blindsight.mcp_server"],
                     input="".join(json.dumps(x)+"\n" for x in calls),text=True,capture_output=True,check=True)
    out=[json.loads(line) for line in p.stdout.splitlines()]
    assert json.loads(out[0]["result"]["content"][0]["text"])==result
    assert out[1]["result"]["content"][0]["text"]==text
    assert out[2]["result"]["isError"] and out[3]["result"]=={}
    assert extract(rp,modules=["stats"]).get("compare_images") is None
