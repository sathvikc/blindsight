import json
import subprocess
import sys
import struct
import zlib

import jsonschema
import numpy as np
import pytest
from PIL import Image

from blindsight import find_occurrences
from blindsight import image_occurrences as occ
from blindsight import mcp_server
from blindsight.mcp_schemas import OUTPUT_SCHEMAS


def save(path, arr):
    Image.fromarray(arr).save(path)
    return path


def boxes(result):
    return [m["box_pixels"] for m in result["matches"]]


def exact(q, r):
    return find_occurrences(q, r, match_mode="exact")


def scalar(q, r):
    h, w = q.shape[:2]
    return [[x, y, x+w, y+h] for y in range(r.shape[0]-h+1)
            for x in range(r.shape[1]-w+1)
            if all(tuple(q[j,i]) == tuple(r[y+j,x+i])
                   for j in range(h) for i in range(w))]


def test_seeded_scalar():
    rng = np.random.default_rng(7842)
    for i in range(300):
        rh, rw = map(int, rng.integers(1, 13, 2))
        h, w = map(int, rng.integers(1, 10, 2))
        r = rng.integers(0, 4, (rh, rw, 3), dtype=np.uint8)
        # Non-contiguous references and query slices are meaningful geometry.
        if i % 3 == 0:
            r = r[:, ::-1]
        if i % 5 == 0:
            r[:] = 27
            q = np.full((h, w, 3), 27, np.uint8)
        elif h <= rh and w <= rw and i % 2 == 0:
            q = r[:h, :w]
        else:
            q = rng.integers(0, 4, (h, w, 3), dtype=np.uint8)
        expected = scalar(q, r)
        actual = occ._exact_search(q, r)
        assert actual["status"] == "complete"
        assert actual["count"] == len(expected)
        assert boxes(actual) == expected[:128]
        assert actual["preview_truncated"] == (len(expected) > 128)


def test_literal_edit_and_appearance_unchanged(tmp_path):
    rng = np.random.default_rng(123)
    q = rng.integers(0, 256, (12, 12, 3), dtype=np.uint8)
    r = rng.integers(0, 256, (60, 100, 3), dtype=np.uint8)
    for x,y in ((10, 10), (60, 10), (30, 40)):
        r[y:y+12,x:x+12] = q
    r[42, 32, 0] ^= 1
    qp, rp = save(tmp_path/"q.png", q), save(tmp_path/"r.png", r)
    old = find_occurrences(qp, rp)
    assert old == find_occurrences(qp, rp, match_mode="appearance")
    assert len(old["matches"]) == 3
    z = exact(qp, rp)
    assert z["count"] == 2 and boxes(z) == [[10,10,22,22],[60,10,72,22]]
    assert z["coordinate_frame"] == "encoded-image-pixel-edges"
    assert z["method"] == "native_rgb8_exact_window"
    assert z["color_space"] == "decoded-rgb8" and not z["exif_applied"]
    assert z["query_size"] == [12,12] and z["reference_size"] == [100,60]
    assert "correlation" not in z["matches"][0]
    assert "Exact pixel windows: 2" in occ.render_occurrences(z)
    assert "Not a count of objects" in occ.render_occurrences(z)
    assert "count" not in old


@pytest.mark.parametrize("width,count,truncated", [(127,127,False),(128,128,False),(129,129,True)])
def test_constant_preview_boundary(width,count,truncated):
    q = np.full((1,1,3), 123, np.uint8)
    r = np.full((1,width,3), 123, np.uint8)
    z = occ._exact_search(q,r)
    assert z["count"] == count
    assert len(z["matches"]) == min(count,128) and z["preview_truncated"] is truncated
    assert z["full_checks"] == z["checked_pixels"] == 0


def test_constant_near_limit_and_overlaps():
    q = np.full((8,8,3), 17, np.uint8)
    r = np.full((2000,4000,3), 17, np.uint8)
    z = occ._exact_search(q, r)
    assert z["count"] == (2000-8+1)*(4000-8+1)
    assert boxes(z) == [[x,0,x+8,8] for x in range(128)]
    assert z["preview_truncated"]
    r[0,0] = 18
    assert occ._exact_search(q,r)["count"] == z["count"] - 1
    assert "Showing first 128" in occ.render_occurrences({**z,"method":occ._EXACT_METHOD})


def test_periodic_complete_and_both_work_caps():
    q = np.zeros((8,8,3), np.uint8)
    q[:,::2] = 255
    r = np.zeros((80,100,3), np.uint8)
    r[:,::2] = 255
    z = occ._exact_search(q,r)
    assert z["status"] == "complete" and z["count"] == 3431 and z["preview_truncated"]
    r = np.zeros((256,256,3), np.uint8)
    r[:,::2] = 255
    z = occ._exact_search(q,r)
    assert z["status"] == "incomplete" and z["reason"] == "work_cap"
    assert z["verified_count_lower_bound"] == z["full_checks"] == 8192
    assert "count" not in z and z["preview_truncated"]
    assert "total unknown" in occ.render_occurrences({**z,"method":occ._EXACT_METHOD})
    q[2,2] = 0  # existing color, unselected interior, every stripe window false
    z = occ._exact_search(q,r)
    assert z["status"] == "incomplete" and z["verified_count_lower_bound"] == 0
    assert not z["matches"] and "count" not in z and not z["preview_truncated"]
    q = np.zeros((256,256,3), np.uint8); q[:,::2] = 255
    r = np.zeros((300,300,3), np.uint8); r[:,::2] = 255
    z = occ._exact_search(q,r)
    assert z["status"] == "incomplete"
    assert z["full_checks"] == 16_000_000 // (256*256)
    assert z["checked_pixels"] == z["full_checks"]*256*256


@pytest.mark.parametrize("bad", [None, False, 2, [], {}, "EXACT", "semantic"])
def test_invalid_mode_no_source_io(bad, monkeypatch):
    monkeypatch.setattr(occ, "_local_file", lambda p: pytest.fail("unexpected path access"))
    with pytest.raises(ValueError, match="match_mode"):
        find_occurrences("q", "r", match_mode=bad)


def test_missing_opencv_pre_io(monkeypatch):
    monkeypatch.setattr(occ, "cv2", None)
    with pytest.raises(RuntimeError, match="OpenCV"):
        exact("q","r")


def test_native_precision_alpha_modes_and_orientation(tmp_path):
    qp = tmp_path/"q.png"; Image.new("RGB",(2,2),(17,34,51)).save(qp)
    rp = tmp_path/"r.png"; Image.new("RGBA",(10,10),(17,34,51,255)).save(rp)
    assert exact(qp,rp)["count"] == 81
    rgba = Image.open(rp).copy();rgba.putpixel((9,9),(17,34,51,0));rgba.save(rp)
    assert exact(qp,rp)["reason"] == "nonopaque_image"
    assert exact(rp,qp)["reason_source"] == "query"
    pal = Image.new("P",(10,10),0);pal.putpalette([17,34,51]+[0]*765);pal.save(rp)
    assert exact(qp,rp)["count"] == 81
    pal.putpixel((9,9),1);pal.save(rp,transparency=1)
    assert exact(qp,rp)["reason"] == "nonopaque_image"
    Image.fromarray(np.full((10,10),32768,np.uint16)).save(rp)
    assert exact(qp,rp)["reason"] == "unsupported_sample_depth"
    def chunk(t,data):
        return struct.pack(">I",len(data))+t+data+struct.pack(">I",zlib.crc32(t+data))
    rgb16=tmp_path/"rgb16.png"
    rgb16.write_bytes(b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">2I5B",2,2,16,2,0,0,0))+
                      chunk(b"IDAT",zlib.compress((b"\0"+b"\x12\x34\x56\x78\x9a\xbc"*2)*2))+chunk(b"IEND",b""))
    assert exact(qp,rgb16)["reason"] == "unsupported_sample_depth"
    assert exact(rgb16,qp)["reason_source"] == "query"
    jpg=tmp_path/"cmyk.jpg";Image.new("CMYK",(10,10)).save(jpg)
    assert exact(qp,jpg)["reason"] == "unsupported_mode"
    tif=tmp_path/"a.tif";Image.new("RGB",(10,10)).save(tif)
    assert exact(qp,tif)["reason"] == "unsupported_format"
    gif=tmp_path/"a.gif";Image.new("RGB",(10,10)).save(gif,save_all=True,append_images=[Image.new("RGB",(10,10),"white")])
    assert exact(qp,gif)["reason"] == "animated_image"
    Image.new("RGB",(10,10)).save(gif)
    assert exact(qp,gif)["reason"] == "unsupported_format"
    apng=tmp_path/"apng.png";Image.new("RGB",(10,10)).save(apng,save_all=True,append_images=[Image.new("RGB",(10,10),"white")])
    assert exact(qp,apng)["reason"] == "animated_image"
    rng=np.random.default_rng(123);a=rng.integers(0,256,(20,30,3),dtype=np.uint8)
    exif=Image.Exif();exif[274]=6
    jpg=tmp_path/"orientation.jpg";Image.fromarray(a).save(jpg,quality=95,exif=exif)
    with Image.open(jpg) as im:im.crop((5,7,8,10)).save(qp)
    assert boxes(exact(qp,jpg)) == [[5,7,8,10]]
    assert exact(qp,jpg)["reference_size"] == [30,20]


def test_header_and_byte_caps_before_load(tmp_path, monkeypatch):
    q=tmp_path/"q.png"; Image.new("RGB",(2,2)).save(q)
    r=tmp_path/"r.png"; Image.new("RGB",(4096,1954)).save(r)
    monkeypatch.setattr(occ,"_opaque_rgb",lambda *args:pytest.fail("unexpected decode"))
    z=exact(q,r);assert z["reason"]=="input_cap" and z["reason_source"]=="reference"
    Image.new("RGB",(257,2)).save(q)
    z=exact(q,r);assert z["reason_source"]=="query"
    Image.new("RGB",(2,2)).save(q);Image.new("RGB",(4097,2)).save(r)
    assert exact(q,r)["reason"]=="input_cap"
    Image.new("RGB",(20,20)).save(r)
    monkeypatch.setattr(Image,"MAX_IMAGE_PIXELS",300)
    with pytest.raises(ValueError,match="pixel"):
        exact(q,r)
    monkeypatch.setattr(Image,"MAX_IMAGE_PIXELS",None)
    with r.open("ab")as fp:fp.truncate(32*1024*1024+1)
    monkeypatch.setattr(Image,"open",lambda *a,**k:pytest.fail("unexpected header"))
    z=exact(q,r);assert z["reason"]=="source_bytes_cap" and z["reason_source"]=="reference"
    assert z["query_size"] is None and z["reference_size"] is None
    assert exact(r,q)["reason_source"]=="query"


def test_close_before_next_decode(tmp_path, monkeypatch):
    q=tmp_path/"q.png";r=tmp_path/"r.png"
    Image.new("RGB",(2,2)).save(q);Image.new("RGB",(10,10)).save(r)
    original=occ._opaque_rgb;seen=[]
    def traced(image,size):
        if seen:
            with pytest.raises(ValueError):
                seen[0].getpixel((0,0))
        seen.append(image)
        return original(image,size)
    monkeypatch.setattr(occ,"_opaque_rgb",traced)
    assert exact(q,r)["count"]==81
    assert len(seen)==2
    with pytest.raises(ValueError):seen[1].getpixel((0,0))


def test_schema_states_and_actual_transports(tmp_path, monkeypatch):
    q=tmp_path/"q.png";r=tmp_path/"r.png"
    Image.new("RGB",(2,2)).save(q);Image.new("RGB",(20,20)).save(r)
    z=exact(q,r);schema=OUTPUT_SCHEMAS["find_occurrences"]
    jsonschema.validate(z,schema)
    old=find_occurrences(q,r);jsonschema.validate(old,schema)
    for bad in ({**z,"verified_count_lower_bound":0},{**z,"method":"same_scale_rgb_pixel_witness"},
                {**z,"status":"incomplete","reason":"work_cap"}):
        with pytest.raises(jsonschema.ValidationError):jsonschema.validate(bad,schema)
    args={"query":str(q),"reference":str(r),"match_mode":"exact","format":"json"}
    call=lambda name,arguments:{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":name,"arguments":arguments}}
    for protocol in ("2025-06-18","2024-11-05"):
        result=mcp_server.handle_message(call("find_occurrences",args),protocol_version=protocol)["result"]
        assert not result["isError"] and json.loads(result["content"][0]["text"])==z
    assert json.loads(subprocess.check_output([sys.executable,"-m","blindsight.cli",str(q),"--find-occurrences-in",str(r),"--occurrence-match-mode","exact","-f","json"]))==z
    cmd=[sys.executable,"-m","blindsight.cli",str(q),"--find-occurrences-in",str(r)]
    assert subprocess.check_output(cmd+["-f","json"])==subprocess.check_output(cmd+["--occurrence-match-mode","appearance","-f","json"])
    reject=subprocess.run(cmd+["--occurrence-match-mode","exact","--occurrence-match-mode","appearance"],capture_output=True)
    assert reject.returncode==2
    reject=subprocess.run([sys.executable,"-m","blindsight.cli","missing","--occurrence-match-mode","exact"],capture_output=True)
    assert reject.returncode==2 and b"requires --find-occurrences-in" in reject.stderr
    monkeypatch.setattr(occ,"_local_file",lambda _:pytest.fail("unexpected I/O"))
    for name,bad in (("find_occurrences",{**args,"match_mode":[]}),("describe_image",{"source":"missing","match_mode":"exact"})):
        result=mcp_server.handle_message(call(name,bad),protocol_version="2025-06-18")["result"]
        assert result["isError"] and "match_mode" in result["content"][0]["text"]
    invalid=mcp_server.handle_message(call("find_occurrences",{**args,"crop":[0,0,1,1]}),protocol_version="2025-06-18")["result"]
    assert invalid["isError"] and "extraction options" in invalid["content"][0]["text"]
    abstain={**z,"status":"abstain","reason":"source_bytes_cap","reason_source":"query","query_size":None,"reference_size":None,"matches":[]}
    for key in ("count","preview_truncated","full_checks","checked_pixels"):abstain.pop(key)
    jsonschema.validate(abstain,schema)
    assert "Not measured:" in occ.render_occurrences(abstain)
    with pytest.raises(jsonschema.ValidationError):jsonschema.validate({**abstain,"count":0},schema)


def test_exact_work_boundary_no_false_incomplete():
    q=np.zeros((1,2,3),np.uint8);q[:,0]=255
    r=np.zeros((128,128,3),np.uint8);r[:,::2]=255
    z=occ._exact_search(q,r)
    assert z["status"]=="complete" and z["count"]==8192 and z["full_checks"]==8192
    r=np.zeros((129,128,3),np.uint8);r[:,::2]=255
    z=occ._exact_search(q,r)
    assert z["status"]=="incomplete" and z["verified_count_lower_bound"]==8192
    q=np.zeros((200,200,3),np.uint8);q[:,::2]=255
    r=np.zeros((599,200,3),np.uint8);r[:,::2]=255
    z=occ._exact_search(q,r)
    assert z["status"]=="complete" and z["count"]==400 and z["checked_pixels"]==16_000_000
    r=np.zeros((600,200,3),np.uint8);r[:,::2]=255
    z=occ._exact_search(q,r)
    assert z["status"]=="incomplete" and z["verified_count_lower_bound"]==400


def test_cli_in_process_mode_contract(tmp_path, capsys):
    from blindsight.cli import main
    q=tmp_path/"q.png";r=tmp_path/"r.png"
    Image.new("RGB",(2,2)).save(q);Image.new("RGB",(5,5)).save(r)
    args=[str(q),"--find-occurrences-in",str(r)]
    assert main(args+["--occurrence-match-mode","exact","-f","json"])==0
    assert json.loads(capsys.readouterr().out)==exact(q,r)
    assert main(args+["--occurrence-match-mode","appearance","-f","json"])==0
    assert json.loads(capsys.readouterr().out)==find_occurrences(q,r)
    for bad in (args+["--occurrence-match-mode","exact","--occurrence-match-mode","appearance"],
                ["missing","--occurrence-match-mode","exact"]):
        with pytest.raises(SystemExit) as raised:
            main(bad)
        assert raised.value.code==2
        assert "occurrence-match-mode" in capsys.readouterr().err


def test_single_frame_apng_preflight_both_orders(tmp_path, monkeypatch):
    def chunk(kind,data):
        return struct.pack(">I",len(data))+kind+data+struct.pack(">I",zlib.crc32(kind+data))
    header=chunk(b"IHDR",struct.pack(">2I5B",2,2,8,2,0,0,0))
    raster=chunk(b"IDAT",zlib.compress((b"\0"+b"\x11\x22\x33"*2)*2))
    ending=chunk(b"IEND",b"")
    signature=b"\x89PNG\r\n\x1a\n"
    static=tmp_path/"static.png";static.write_bytes(signature+header+raster+ending)
    animated=tmp_path/"single-apng.png"
    animated.write_bytes(signature+header+chunk(b"acTL",struct.pack(">2I",1,0))+
                         chunk(b"fcTL",struct.pack(">5I2H2B",0,2,2,0,0,1,10,0,0))+raster+ending)
    with Image.open(animated) as im:
        assert im.n_frames==1 and not im.is_animated and im.custom_mimetype=="image/apng"
    original=occ._opaque_rgb
    monkeypatch.setattr(occ,"_opaque_rgb",lambda *a,**k:pytest.fail("decoded before APNG refusal"))
    for first,second,source in ((animated,static,"query"),(static,animated,"reference")):
        got=exact(first,second)
        assert got["status"]=="abstain" and got["reason"]=="animated_image"
        assert got["reason_source"]==source and "count" not in got
    monkeypatch.setattr(occ,"_opaque_rgb",original)
    assert exact(static,static)["count"]==1
