import base64
import json
from types import SimpleNamespace

import jsonschema
import pytest
from PIL import Image

from blindsight import extract, locate_text, mcp_server
from blindsight.cli import main
from blindsight.extractor import SelectionError
from blindsight.mcp_schemas import OUTPUT_SCHEMAS
from blindsight.modules import ocr
from blindsight.text_locations import project_text_locations, validate_text_query


def word(text, x, y=20, width=20, height=20, line=1, **kw):
    return dict(text=text, conf=kw.get("conf", 96), left=x, top=y,
                width=width, height=height, line=(1,1,line), **{k:v for k,v in kw.items() if k != "conf"})


@pytest.fixture
def scene(tmp_path, monkeypatch):
    p = tmp_path / "words.png"
    Image.new("RGB", (400, 200), "white").save(p)
    monkeypatch.setattr(ocr, "pytesseract", SimpleNamespace(TesseractNotFoundError=OSError))
    monkeypatch.setattr(ocr, "_candidates", lambda gray: iter([]))
    # Two ordinary matches, a nearby substring, a separated sequence, and
    # a visually separate OCR line. All use actual OCR module formatting.
    monkeypatch.setattr(ocr, "_extract_words", lambda image: [
        word("Café",10),word("menu:",36),word("private-other",90),
        word("Café",10,y=50,line=2),word("menu:",110,y=50,line=2),
        word("Cafés",10,y=80,line=3),word("menu:",35,y=80,line=3),
        word("Café",10,y=110,line=4),word("menu:",20,y=140,line=5),
    ])
    return p


def schema(out):
    jsonschema.validate(out, OUTPUT_SCHEMAS["locate_text"])
    return out


def test_literal_repeats_and_gap_policy(scene):
    r=schema(locate_text(scene,"  Café\t menu: \n",max_gap_ratio=1))
    assert r["query"]=="Café menu:" and r["observed_match_count"]==2 and r["status"]=="observed"
    assert not r["matches_truncated"] and not r["word_boxes_truncated"]
    a,b=r["matches"]
    assert a["bbox"]==[.025,.1,.14,.2] and a["gap_ratio"]==pytest.approx(.3)
    assert a["gap_policy"]=="within_limit" and b["gap_policy"]=="exceeds_limit"
    assert b["gap_ratio"]==pytest.approx(4)
    assert a["words"][0]["text"]=="Café" and a["words"][0]["confidence"]==96
    assert "private-other" not in json.dumps(r)
    for q in ("café menu:","Café menu","Caf menu:","menu: Café", "Cafe\u0301 menu:"):
        absent=schema(locate_text(scene,q));assert absent["observed_match_count"]==0 and absent["matches"]==[]
    default=locate_text(scene,"Café menu:",match_limit=1)
    assert default["matches_truncated"] and default["observed_match_count"]==2
    assert "gap_policy" not in default["matches"][0]
    single=locate_text(scene,"Café",max_gap_ratio=0)
    assert all(m["gap_ratio"]==0 and m["gap_policy"]=="within_limit" for m in single["matches"])


def test_nonhorizontal_and_unlocated(scene, monkeypatch):
    # Reversed and non-overlapping native rectangles do not support the
    # horizontal gap diagnostic; their actual measured boxes remain useful.
    monkeypatch.setattr(ocr,"_extract_words",lambda image:[
      word("A",100),word("B",20),word("A",20,y=50,line=2),word("B",50,y=90,line=2),
      word("A",10,y=130,line=3,width=0),word("B",50,y=130,line=3),
      word("A",-2,line=4),word("B",20,line=4)])
    r=schema(locate_text(scene,"A B",max_gap_ratio=1))
    assert [m["status"] for m in r["matches"]]==["located","located","unlocated","unlocated"]
    assert all(m["gap_policy"]=="not_measured" and m["gap_ratio"] is None for m in r["matches"])
    assert all(m["reason"]=="word_extent_unavailable" for m in r["matches"][2:])
    # A winning deskew pass emits a genuine affine quadrilateral.
    calls=[]
    def words(image):
        calls.append(image.size)
        return [] if len(calls)==1 else [word("A",10),word("B",35)]
    monkeypatch.setattr(ocr,"_extract_words",words)
    monkeypatch.setattr(ocr,"_candidates",lambda gray: iter([("deskewed", Image.new("RGB",(400,200)), lambda x,y:(x-y*.1+10,y+x*.1))]))
    r=locate_text(scene,"A B",max_gap_ratio=1)
    assert r["ocr_pass"]=="deskewed" and r["matches"][0]["gap_policy"]=="not_measured"
    assert r["matches"][0]["status"]=="located" and len(calls)==2


def test_cap_and_overlapping_observations(scene, monkeypatch):
    monkeypatch.setattr(ocr,"_extract_words",lambda image:[word("same",10,line=i) for i in range(1998)] + [
        word("A",10,line=2000),word("A",35,line=2000),word("A",60,line=2000)])
    r=schema(locate_text(scene,"A A",max_gap_ratio=1))
    assert r["observed_match_count"]==2 and r["word_boxes_truncated"] and r["word_boxes_count"]==2000
    assert r["matches"][0]["status"]=="located"
    assert r["matches"][1]==dict(line=1998,status="unlocated",reason="word_link_unavailable",gap_ratio=None,gap_policy="not_measured")
    r=locate_text(scene,"same",match_limit=32)
    assert r["observed_match_count"]==1998 and len(r["matches"])==32 and r["matches_truncated"]
    # An engine record may contain multiple whitespace-separated parts;
    # there is no independent word box for either part of that record.
    monkeypatch.setattr(ocr,"_extract_words",lambda image:[word("two words",10,width=50),word("next",70)])
    r=locate_text(scene,"words next")
    assert r["observed_match_count"]==1 and r["matches"][0]["status"]=="unlocated"
    assert locate_text(scene,"next")["matches"][0]["status"]=="located"


def test_unavailable_and_empty(scene,monkeypatch,capsys):
    monkeypatch.setattr(ocr,"_extract_words",lambda image: [])
    r=schema(locate_text(scene,"none"));assert r["status"]=="observed" and r["observed_match_count"]==0 and r["ocr_confidence"] is None
    monkeypatch.setattr(ocr,"pytesseract",None)
    r=schema(locate_text(scene,"none"));assert r["status"]=="ocr_unavailable" and "observed_match_count" not in r
    assert main([str(scene),"--locate-text","none"])==0 and "OCR unavailable:" in capsys.readouterr().out


@pytest.mark.parametrize("q,limit,gap",[(None,8,None),(1,8,None),("x"*513,8,None),("\ud800",8,None),
    (" \t",8,None),("a "*33,8,None),("a\x00b",8,None),("ok",0,None),("ok",33,None),("ok",True,None),
    ("ok",1,-1),("ok",1,True),("ok",1,"1"),("ok",1,float('nan')),("ok",1,float('inf')),("ok",1,1001)])
def test_invalid_before_io(q,limit,gap):
    with pytest.raises(SelectionError):locate_text("/missing",q,match_limit=limit,max_gap_ratio=gap)
    args={"source":"/missing","query":q,"match_limit":limit,"format":"json"}
    if gap is not None:args["max_gap_ratio"]=gap
    with pytest.raises(SelectionError):mcp_server._tool_locate_text(args)


def test_cli_and_mcp_paths(scene,capsys,monkeypatch):
    crop=(0,.05,1,1); query="Café menu:"; opts={"match_limit":2,"max_gap_ratio":1}
    expected=locate_text(scene,query,crop=crop,**opts)
    args={"source":str(scene),"query":query,"crop":list(crop),"format":"json",**opts}
    assert expected["region"]["box_pixels"]==[0,10,400,200]
    assert mcp_server._tool_locate_text(args,native=True)==expected
    assert json.loads(mcp_server._tool_locate_text(args))==expected
    schema(expected)
    assert main([str(scene),"--locate-text",query,"--crop","0",".05","1","1","--text-match-limit","2","--text-max-gap-ratio","1","-f","json"])==0
    assert json.loads(capsys.readouterr().out)==expected
    assert main([str(scene),"--locate-text",query,"--crop","0",".05","1","1"])==0
    text=capsys.readouterr().out;assert "2 observed candidates" in text and "region:" in text
    data_uri="data:image/png;base64,"+base64.b64encode(scene.read_bytes()).decode()
    res=mcp_server._tool_locate_text(args|{"source":data_uri},native=True)
    assert res.pop("source")!=expected.pop("source") and res==expected
    for argv in ([str(scene),"--text-match-limit","2"],[str(scene),"--text-max-gap-ratio","1"],
                 [str(scene),"--locate-text",query,"--ocr-word-extents"],[str(scene),"--locate-text",query,"--modules","ocr"],
                 [str(scene),"--locate-text",query,"--ocr-order","engine"],[str(scene),"--locate-text",query,"--max-chars","20"],
                 [str(scene),"--locate-text",query,"--enable-plugins"],[str(scene),"--locate-text",query,"--codes-backend","zxing"],
                 [str(scene),"--locate-text",query,"--ocr-word-limit","100"],[str(scene),"--locate-text",query,"--ocr-word-limit","80"],
                 [str(scene),"--locate-text",query,"--ocr-order","spatial"],["/missing","--locate-text",""]):
        assert main(argv)==2;capsys.readouterr()
    assert main(["/missing","--locate-text",query])==1;capsys.readouterr()
    for bad in ({"max_gap_ratio":None},{"unknown":True}):
        with pytest.raises(mcp_server.SourceError):mcp_server._tool_locate_text(args|bad)
    assert "Observed OCR tokens" in mcp_server._tool_locate_text(args|{"format":"text"})
    # Valid source but invalid crop receives an error before extraction.
    with pytest.raises(SelectionError):mcp_server._tool_locate_text(args|{"crop":[0,0,0,0]})


def test_internal_projection_verifies_link_before_geometry(scene,monkeypatch):
    d=extract(scene,modules=["ocr"],ocr_word_extents=True,ocr_order="engine")
    # A future mismatch between emitted representations must not assign a
    # stale box to a different word, even if later text looks plausible.
    d.get("ocr").data["word_boxes"][0]["text"]="different"
    r=project_text_locations(d,("Café","menu:"),8,None)
    assert r["observed_match_count"]==2 and all(m["status"]=="unlocated" for m in r["matches"])
    # Missing extent versus malformed geometry both decline a union.
    d=extract(scene,modules=["ocr"],ocr_word_extents=True,ocr_order="engine")
    d.get("ocr").data["word_extents"][0]["quad"]=[]
    r=project_text_locations(d,("Café","menu:"),8,None)
    assert r["matches"][0]["reason"]=="word_extent_unavailable"
    d.results=[]
    assert project_text_locations(d,("Café",),8,None)["status"]=="ocr_unavailable"


def test_diagnostics_render(scene,capsys,monkeypatch):
    calls=[]
    def words(image):
        calls.append(1)
        conf=30 if len(calls)==1 else 96
        number="12" if len(calls)==1 else "13"
        return [word(number,10,conf=conf)] + [word("other",35,line=i+2,conf=conf) for i in range(2000)]
    monkeypatch.setattr(ocr,"_extract_words",words)
    monkeypatch.setattr(ocr,"_candidates",lambda gray:iter([("binarized",Image.new("RGB",(400,200)),lambda x,y:(x,y))]))
    assert main([str(scene),"--locate-text","13"])==0
    out=capsys.readouterr().out
    assert "Word geometry capped" in out and "OCR passes disagreed" in out
    assert "other" not in out and '"original"' not in out


def test_unavailable_does_not_echo_ocr_error(scene,monkeypatch):
    def failed(image):raise RuntimeError("unrelated recognized text in exception")
    monkeypatch.setattr(ocr,"_extract_words",failed)
    r=locate_text(scene,"query")
    assert r["status"]=="ocr_unavailable" and "unrelated" not in json.dumps(r)
    def no_tesseract(image):raise OSError("binary missing")
    monkeypatch.setattr(ocr,"_extract_words",no_tesseract)
    assert "PATH" in locate_text(scene,"query")["reason"]


def test_native_structured_and_legacy_roundtrip(scene,monkeypatch):
    args={"source":str(scene),"query":"Café menu:","format":"json"}
    result=locate_text(scene,args["query"])
    params={"name":"locate_text","arguments":args}
    modern=mcp_server._handle_tools_call(params,structured=True,json_only=True)
    legacy=mcp_server._handle_tools_call(params,structured=False,json_only=False)
    assert modern["structuredContent"]==result==json.loads(legacy["content"][0]["text"])
    assert "structuredContent" not in legacy
    assert modern["isError"] is False
    invalid=mcp_server._handle_tools_call({"name":"locate_text","arguments":args|{"format":"text"}},structured=True,json_only=True)
    assert invalid["isError"] and "structuredContent" not in invalid
    monkeypatch.setattr(ocr,"pytesseract",None)
    assert mcp_server._handle_tools_call(params,structured=True,json_only=True)["structuredContent"]["status"]=="ocr_unavailable"
