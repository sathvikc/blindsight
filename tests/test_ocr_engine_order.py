"""Native engine order is opt-in and never claims verified human reading order."""
from __future__ import annotations

import json
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont
import pytest

from blindsight import extract
from blindsight.context import load_context
from blindsight.extractor import SelectionError
from blindsight.mcp_server import _extract_from_source
from blindsight.modules import ocr


def word(text,block,paragraph,line,left,top,width=35,height=12,conf=96):
    return dict(text=text,line=(block,paragraph,line),left=left,top=top,width=width,height=height,conf=conf)


def test_engine_preserves_native_block_word_sequence_and_contiguous_runs():
    words=[
        word("left-one",1,1,1,25,150),word("first-native",1,1,2,60,180),
        word("second-native",1,1,2,25,180),
        word("left-two",2,1,1,25,300),
        word("right-one",3,1,1,215,20),
        word("right-two",3,2,1,215,45),
    ]
    spatial=ocr._order_lines(words)
    native=ocr._order_lines(words,order="engine")
    assert [x["text"] for x in spatial]==["right-one","right-two","left-one","second-native first-native","left-two"]
    assert [x["text"] for x in native]==["left-one","first-native second-native","left-two","right-one","right-two"]
    assert ocr._engine_order_evidence(native)=={
        "mode":"engine","human_order_verified":False,"blocks":[
            {"block_id":1,"line_range":[0,2],"paragraphs":[{"paragraph_id":1,"line_range":[0,2]}]},
            {"block_id":2,"line_range":[2,3],"paragraphs":[{"paragraph_id":1,"line_range":[2,3]}]},
            {"block_id":3,"line_range":[3,5],"paragraphs":[{"paragraph_id":1,"line_range":[3,4]},{"paragraph_id":2,"line_range":[4,5]}]},
        ]}
    odd=[words[0],words[3],words[0]]
    assert [r["text"] for r in ocr._order_lines(odd,order="engine")]==["left-one","left-two","left-one"]


def test_no_extra_calls_and_geometry_layout_priority_unchanged(tmp_path,monkeypatch):
    if ocr.pytesseract is None:pytest.skip("pytesseract absent")
    p=tmp_path/"scene.png";im=Image.new("RGB",(600,500),"white");d=ImageDraw.Draw(im)
    d.rectangle((10,10,165,380),fill="#274e84")
    d.rectangle((205,10,370,160),fill="#c62d42");im.save(p)
    words=[word(f"left{i}",1 if i<4 else 2,1,i+1,35,130+i*25) for i in range(9)]
    words.extend(word(f"right{i}",3,1,i+1,250,30+i*20) for i in range(4))
    calls=[]
    def fake(_):
        calls.append(1)
        return [dict(w) for w in words]
    monkeypatch.setattr(ocr,"_extract_words",fake)
    old=extract(str(p),modules=["ocr","regions","shapes"],ocr_word_extents=True)
    new=extract(str(p),modules=["ocr","regions","shapes"],ocr_word_extents=True,ocr_order="engine")
    assert len(calls)==2
    a,b=old.get("ocr").data,new.get("ocr").data
    assert b["text"]==" ".join(w["text"] for w in words)
    assert a["text"]!=b["text"]
    assert b["reading_order"]["human_order_verified"] is False
    for key in a.keys()-{"text","lines","paragraphs","line_boxes"}:assert a[key]==b[key],key
    assert sorted(a["lines"])==sorted(b["lines"])
    assert b["lines"]==[x["text"] for x in b["line_boxes"]]
    assert b["lines"]==[x for para in b["paragraphs"] for x in para]
    assert old.get("layout") is not None and old.get("layout").data["links"]
    for name in ("regions","shapes","layout"):assert old.get(name).data==new.get(name).data
    assert "not verified human order" in new.to_text()
    assert "reading order:" not in old.to_text()


@pytest.mark.parametrize("invalid",[True,False,0,None,[],{},"auto","native"])
def test_order_validated_before_source_io(invalid):
    with pytest.raises(SelectionError,match="ocr_order"):extract("/no/file",ocr_order=invalid)
    with pytest.raises(SelectionError,match="ocr_order"):_extract_from_source("/no/file",ocr_order=invalid)


def test_empty_and_unavailable_are_not_semantic_order_claims(tmp_path,monkeypatch):
    if ocr.pytesseract is None:pytest.skip("pytesseract absent")
    p=tmp_path/"blank.png";Image.new("RGB",(64,64),"white").save(p)
    monkeypatch.setattr(ocr,"_extract_words",lambda _:[])
    d=extract(str(p),modules=["ocr"],ocr_order="engine")
    assert d.get("ocr").data["word_count"]==0
    assert d.get("ocr").data["reading_order"]=={"mode":"engine","human_order_verified":False,"blocks":[]}
    assert "not verified human order" in d.to_text() and "none detected" in d.to_text()
    assert "reading_order" not in extract(str(p),modules=["ocr"]).get("ocr").data
    monkeypatch.setattr(ocr,"pytesseract",None)
    assert not extract(str(p),modules=["ocr"],ocr_order="engine").get("ocr").available


def test_actual_installed_cli_mcp_crop_frame_and_display(tmp_path):
    if ocr.pytesseract is None:pytest.skip("pytesseract absent")
    try:ocr.pytesseract.get_tesseract_version()
    except Exception:pytest.skip("Tesseract unavailable")
    p=tmp_path/"page.png";im=Image.new("RGB",(600,300),"white");d=ImageDraw.Draw(im)
    f=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",30)
    d.text((20,60),"FIRST SECTION",font=f,fill="black")
    d.text((20,120),"Visible word 7391",font=f,fill="black")
    d.text((320,20),"NEXT SECTION",font=f,fill="black")
    d.text((320,90),"Printed result",font=f,fill="black")
    im.save(p)
    opts={"ocr_order":"engine"}
    api=extract(str(p),modules=["ocr"],**opts).to_json()
    assert api["modules"]["ocr"]["data"]["word_count"]>0
    c=subprocess.run([sys.executable,"-m","blindsight",str(p),"-m","ocr","-f","json","--ocr-order","engine"],capture_output=True,text=True,check=True)
    assert json.loads(c.stdout)==api
    def call(name,src,**args):
        req=dict(jsonrpc="2.0",id=1,method="tools/call",params=dict(name=name,arguments=dict(source=str(src),**opts,**args)))
        v=subprocess.run([sys.executable,"-m","blindsight.mcp_server"],input=json.dumps(req)+"\n",capture_output=True,text=True,check=True)
        r=json.loads(v.stdout)["result"];assert not r["isError"],r
        return r["content"][0]["text"]
    assert json.loads(call("describe_image",p,modules=["ocr"],format="json"))==api
    text=call("read_text",p,include_positions=True)
    assert "not verified human order" in text and "line positions" in text
    crop=json.loads(call("inspect_region",p,x0=0,y0=0,x1=.5,y1=1,modules=["ocr"],format="json"))
    assert crop["region"]["box_pixels"]==[0,0,300,300]
    assert crop["modules"]["ocr"]["data"]["reading_order"]["mode"]=="engine"

    gif=tmp_path/"frames.gif";Image.new("RGB",im.size,"white").save(gif,save_all=True,append_images=[im],duration=200)
    g=extract(str(gif),modules=["ocr"],frame_index=1,**opts)
    assert g.source_frame["decoder_frame_index"]==1 and g.get("ocr").data["reading_order"]["mode"]=="engine"
    j=tmp_path/"oriented.png";e=Image.Exif();e[274]=6;im.transpose(Image.Transpose.ROTATE_90).save(j,exif=e)
    orient=extract(str(j),modules=["ocr"],coordinate_frame="display",**opts)
    assert orient.source_orientation["applied_by"]=="blindsight"
    assert orient.get("ocr").data["reading_order"]["mode"]=="engine"
    region=json.loads(call("inspect_region",j,x0=0,y0=0,x1=.5,y1=1,coordinate_frame="display",modules=["ocr"],format="json"))
    assert region["region"]["coordinate_frame"]=="crop-local-display"
    assert region["modules"]["ocr"]["data"]["reading_order"]["mode"]=="engine"


def test_pairwise_does_not_accept_ocr_order(tmp_path):
    from blindsight import mcp_server
    req=dict(jsonrpc="2.0",id=1,method="tools/call",params=dict(name="locate_image",arguments=dict(ocr_order="engine")))
    d=mcp_server.handle_message(req)["result"]
    assert d["isError"] and "do not accept OCR order" in d["content"][0]["text"]
    c=subprocess.run([sys.executable,"-m","blindsight","/missing","--locate-in","/also-missing","--ocr-order","engine"],capture_output=True,text=True)
    assert c.returncode==2 and "does not accept extraction options" in c.stderr
