"""Pairwise location is explicit, conservative and independent of extract()."""
from __future__ import annotations
import json
import subprocess
import sys

import cv2
import numpy as np
import pytest
from PIL import Image

from blindsight import extract, locate_image
from blindsight.image_relation import render_location


def texture(seed=41, w=960, h=640):
    rng=np.random.default_rng(seed)
    image=np.full((h,w,3),235,np.uint8)
    for _ in range(220):
        x,y=map(int,rng.integers([15,15],[w-15,h-15]))
        c=tuple(map(int,rng.integers(0,230,3)))
        radius=int(rng.integers(3,13))
        cv2.circle(image,(x,y),radius,c,2)
        cv2.line(image,(x,y),(x+radius,y-radius),c,2)
    return image


def save(path, image):
    Image.fromarray(image).save(path)
    return path


@pytest.mark.parametrize("angle,scale", [(0,1.), (18,1.25), (90,1.), (-22,1.4)])
def test_measured_map_on_transformed_query(tmp_path, angle, scale):
    ref=texture(w=1500,h=1000)
    # Use spatially rich, nonrepeated texture for the positive contract. Sparse
    # repetitive glyphs below intentionally have weaker feature evidence.
    rng=np.random.default_rng(42)
    noise=rng.integers(20,235,(250,375,3),np.uint8)
    noise=cv2.resize(noise,(1500,1000),interpolation=cv2.INTER_CUBIC)
    ref=cv2.addWeighted(ref,.35,noise,.65,0)
    qw,qh=560,360
    M=cv2.getRotationMatrix2D((0,0),angle,scale)
    M[:,2]=np.array([750,500])-M[:,:2]@np.array([(qw-1)/2,(qh-1)/2])
    query=cv2.warpAffine(ref,M,(qw,qh),flags=cv2.INTER_LINEAR|cv2.WARP_INVERSE_MAP)
    rp=save(tmp_path/"reference.png",ref);qp=save(tmp_path/"query.jpg",query)
    got=locate_image(qp,rp)
    assert got["status"]=="mapped",got
    assert got==locate_image(qp,rp)
    assert got["reference_size"]==[1500,1000]
    assert max(got["reference_working_size"])==1200
    assert got["query_size"]==[qw,qh] and not got["exif_applied"]
    corners=np.array([[0,0],[qw-1,0],[qw-1,qh-1],[0,qh-1]],float)
    N=np.asarray(got["query_to_reference"])
    assert N.shape==(2,3)
    actual=(((corners+.5)/[qw,qh])@N[:,:2].T+N[:,2])*[1500,1000]-.5
    expected=corners@M[:,:2].T+M[:,2]
    assert np.max(np.linalg.norm(actual-expected,axis=1))<3
    e=got["evidence"]
    assert e["inlier_count"]>=12
    assert 6<=len(e["observed_correspondences"])<=16
    assert e["inlier_count"]<=e["distinct_matches"]
    assert e["pixels"]["coverage"]>=.97


def test_sparse_scaled_crop_may_abstain_but_must_not_mislocate(tmp_path):
    # The same sparse family used in the initial unit probe before richer
    # positive fixtures were added. No thresholds were changed.
    ref=texture(w=1500,h=1000)
    query=ref[320:680,470:1030]
    result=locate_image(save(tmp_path/"q.jpg",query),save(tmp_path/"r.png",ref))
    if result["status"]=="mapped":
        quad=np.asarray(result["reference_quad"])*[1500,1000]
        truth=np.array([[470,320],[1030,320],[1030,680],[470,680]])
        assert np.max(np.linalg.norm(quad-truth,axis=1))<4
    else:
        assert "query_to_reference" not in result


def test_ambiguous_exact_duplicate_abstains(tmp_path):
    tile=texture(w=330,h=230)
    r=np.full((580,960,3),244,np.uint8)
    r[20:250,30:360]=tile
    r[310:540,600:930]=tile
    result=locate_image(save(tmp_path/"q.png",tile),save(tmp_path/"r.png",r))
    assert result["status"]=="abstain"
    assert "query_to_reference" not in result
    assert "Insufficient evidence" in render_location(result)


def test_unrelated_and_featureless_abstain(tmp_path):
    a=save(tmp_path/"a.png",texture(1))
    b=save(tmp_path/"b.png",texture(2))
    c=save(tmp_path/"blank.png",np.full((320,480,3),80,np.uint8))
    for query,ref in [(a,b),(c,c),(c,b)]:
        result=locate_image(query,ref)
        assert result["status"]=="abstain"
        assert "evidence" not in result and "reference_quad" not in result


def test_small_and_invalid_inputs_are_bounded(tmp_path):
    a=save(tmp_path/"tiny.png",np.zeros((6,10,3),np.uint8))
    assert locate_image(a,a)["reason"]=="image_too_small"
    with pytest.raises(FileNotFoundError):
        locate_image(a,tmp_path/"not-found.png")


def test_cli_mcp_and_default_descriptor(tmp_path):
    ref=texture()
    a=save(tmp_path/"ref.png",ref)
    b=save(tmp_path/"query.png",ref[110:510,200:800])
    result=locate_image(b,a)
    assert result["status"]=="mapped"
    p=subprocess.run([sys.executable,"-m","blindsight",str(b),"--locate-in",str(a),"-f","json"],capture_output=True,text=True,check=True)
    assert json.loads(p.stdout)==result
    p=subprocess.run([sys.executable,"-m","blindsight",str(b),"--locate-in",str(a)],capture_output=True,text=True,check=True)
    assert p.stdout.rstrip()==render_location(result)
    p=subprocess.run([sys.executable,"-m","blindsight",str(b),"--locate-in",str(a),"-m","colors"],capture_output=True,text=True)
    assert p.returncode==2
    calls=[]
    for i,fmt in enumerate(("json","text"),1):
        calls.append({"jsonrpc":"2.0","id":i,"method":"tools/call","params":{"name":"locate_image","arguments":{"query":str(b),"reference":str(a),"format":fmt}}})
    calls.append({"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"locate_image","arguments":{"query":"https://example.invalid/no-network","reference":str(a)}}})
    calls.append({"jsonrpc":"2.0","id":4,"method":"ping"})
    p=subprocess.run([sys.executable,"-m","blindsight.mcp_server"],
                     input="".join(json.dumps(c)+"\n" for c in calls),text=True,capture_output=True,check=True)
    responses=[json.loads(line) for line in p.stdout.splitlines()]
    assert json.loads(responses[0]["result"]["content"][0]["text"])==result
    assert responses[1]["result"]["content"][0]["text"]==render_location(result)
    assert responses[2]["result"]["isError"]
    assert responses[3]["result"]=={}
    assert extract(a,modules=["stats"]).get("stats").available
    assert extract(a,modules=["stats"]).get("locate_image") is None
