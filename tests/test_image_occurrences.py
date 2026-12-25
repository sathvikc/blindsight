import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from blindsight import extract, find_occurrences
from blindsight.image_occurrences import render_occurrences


def patch():
    q = Image.new("RGB", (42, 34), (245, 245, 245))
    d = ImageDraw.Draw(q)
    d.rounded_rectangle((3, 3, 38, 30), 5, fill=(48, 90, 155))
    d.ellipse((10, 7, 19, 16), fill=(252, 201, 70))
    d.polygon([(5, 26), (20, 15), (28, 24), (36, 14), (36, 27)], fill=(230, 230, 240))
    return q


def images(tmp_path):
    q = patch()
    r = Image.new("RGB", (230, 140), (245, 245, 245))
    pos = [(12, 17), (120, 20), (62, 90)]
    for p in pos:
        r.paste(q, p)
    altered = q.copy()
    ImageDraw.Draw(altered).rectangle((8, 6, 21, 17), fill=(48, 90, 155))
    r.paste(altered, (175, 40))
    qp, rp = tmp_path/"query.png", tmp_path/"reference.png"
    q.save(qp); r.save(rp)
    return qp, rp, pos


def test_same_scale_pixel_witnesses(tmp_path):
    qp, rp, positions = images(tmp_path)
    got = find_occurrences(qp, rp)
    assert got == find_occurrences(qp, rp)
    assert got["status"] == "matches"
    assert got["query_size"] == [42, 34]
    assert got["reference_size"] == [230, 140]
    assert got["exif_applied"] is False
    assert got["coordinate_frame"] == "encoded-image-pixel-edges"
    assert [m["box_pixels"] for m in got["matches"]] == [
        [x,y,x+42,y+34] for x,y in positions]
    for m in got["matches"]:
        x0,y0,x1,y1 = m["box_pixels"]
        assert m["reference_bbox"] == [x0/230,y0/140,x1/230,y1/140]
        assert m["mean_rgb_error"] == 0
        assert m["fraction_max_channel_error_gt35"] == 0
        assert m["worst_tile_mean_rgb_error"] == 0
    assert extract(rp, modules=["stats"]).get("image_occurrences") is None
    assert "Not an exhaustive object count" in render_occurrences(got)


def test_jpeg_witness(tmp_path):
    qp, rp, positions = images(tmp_path)
    jpg = tmp_path/"reference.jpg"
    Image.open(rp).save(jpg, quality=96, subsampling=0)
    got = find_occurrences(qp,jpg)
    assert got["status"] == "matches"
    assert [m["box_pixels"] for m in got["matches"]] == [
        [x,y,x+42,y+34] for x,y in positions]
    assert all(0 <= m["mean_rgb_error"] <= 6 for m in got["matches"])


def test_abstain_and_no_match(tmp_path):
    qp,rp,_=images(tmp_path)
    blank=tmp_path/"blank.png";Image.new("RGB",(120,90),"white").save(blank)
    assert find_occurrences(qp,blank)["status"]=="no_match"
    assert find_occurrences(blank,rp)["reason"]=="low_texture"
    small=tmp_path/"small.png";Image.new("RGB",(7,12)).save(small)
    assert find_occurrences(small,rp)["reason"]=="input_cap"
    wide=tmp_path/"wide.png";Image.new("RGB",(4097,20)).save(wide)
    assert find_occurrences(qp,wide)["reason"]=="input_cap"
    # Transparent images cannot be treated as opaque RGB matches.
    alpha=tmp_path/"alpha.png";Image.new("RGBA",(42,34),(255,0,0,0)).save(alpha)
    assert find_occurrences(alpha,rp)["reason"]=="nonopaque_image"
    opaque=tmp_path/"opaque.png";patch().convert("RGBA").save(opaque)
    assert find_occurrences(opaque,rp)["matches"]==find_occurrences(qp,rp)["matches"]
    gif=tmp_path/"motion.gif"
    patch().save(gif,save_all=True,append_images=[Image.new("RGB",(42,34),"white")],duration=100)
    assert find_occurrences(gif,rp)["reason"]=="animated_image"
    with pytest.raises(FileNotFoundError):
        find_occurrences("https://example.invalid/not-fetched",rp)
    with pytest.raises(ValueError):
        find_occurrences(tmp_path,rp)
    if hasattr(os,"mkfifo"):
        fifo=tmp_path/"fifo";os.mkfifo(fifo)
        with pytest.raises(ValueError):find_occurrences(fifo,rp)


def test_overlap_and_caps_do_not_return_partial_list(tmp_path):
    tile=Image.new("RGB",(8,20),"white")
    ImageDraw.Draw(tile).rectangle((1,2,4,17),fill="black")
    q=Image.new("RGB",(24,20));r=Image.new("RGB",(72,20))
    for x in range(0,24,8):q.paste(tile,(x,0))
    for x in range(0,72,8):r.paste(tile,(x,0))
    qp=tmp_path/"q.png";rp=tmp_path/"r.png";q.save(qp);r.save(rp)
    result=find_occurrences(qp,rp)
    assert result["reason"]=="ambiguous_overlap" and result["matches"]==[]
    q=patch();r=Image.new("RGB",(1000,700),(245,245,245))
    for y in range(0,650,40):
        for x in range(0,960,48):r.paste(q,(x,y))
    q.save(qp);r.save(rp)
    result=find_occurrences(qp,rp)
    assert result["reason"]=="result_cap" and result["matches"]==[]
    # Smaller distinct tile arranged densely enough to exceed proposal cap.
    q=Image.new("RGB",(10,10),"white");ImageDraw.Draw(q).rectangle((2,2,7,7),fill="black")
    r=Image.new("RGB",(500,500),"white")
    for y in range(0,490,12):
        for x in range(0,490,12):r.paste(q,(x,y))
    q.save(qp);r.save(rp)
    result=find_occurrences(qp,rp)
    assert result["reason"]=="proposal_cap" and result["proposal_count"]>1024
    assert result["matches"]==[]


def test_cli_and_mcp_equal_python(tmp_path):
    qp,rp,_=images(tmp_path)
    got=find_occurrences(qp,rp)
    cli=[sys.executable,"-m","blindsight.cli",str(qp),"--find-occurrences-in",str(rp)]
    assert json.loads(subprocess.check_output(cli+["-f","json"]))==got
    assert subprocess.check_output(cli).decode().strip()==render_occurrences(got)
    reject=subprocess.run(cli+["-m","ocr"],capture_output=True)
    assert reject.returncode==2 and b"does not accept extraction options" in reject.stderr
    for fmt in ("json","text"):
        call={"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"find_occurrences","arguments":{"query":str(qp),"reference":str(rp),"format":fmt}}}
        response=json.loads(subprocess.check_output([sys.executable,"-m","blindsight.mcp_server"],input=(json.dumps(call)+"\n").encode()))
        content=response["result"]["content"][0]["text"]
        assert (json.loads(content)==got if fmt=="json" else content==render_occurrences(got))
