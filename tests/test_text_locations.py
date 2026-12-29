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


@pytest.mark.parametrize("ratio,height,gap",[(.5,10,5),(1.,23,23),(.3,10,3)])
def test_inclusive_native_spacing_exact_and_adjacent_limits(scene, monkeypatch, ratio, height, gap):
    # W-9 ZIP code witness: pixel edges [255,631,277,641] and [282,631,314,641].
    # Odd native dimensions make normalized subtraction slightly too large.
    import math
    Image.new("RGB",(1275,1650),"white").save(scene)
    monkeypatch.setattr(ocr,"_extract_words",lambda image:[
        word("ZIP",255,y=631,width=22,height=height),word("code",277+gap,y=631,width=32,height=height)])
    for limit,policy in [(math.nextafter(ratio,0.),"exceeds_limit"),(ratio,"within_limit"),
                         (math.nextafter(ratio,float('inf')),"within_limit")]:
        match=locate_text(scene,"ZIP code",max_gap_ratio=limit)["matches"][0]
        assert match["gap_ratio"]==ratio and match["gap_policy"]==policy
        assert match["bbox"][0]==255/1275 and match["bbox"][1]==631/1650


@pytest.mark.parametrize("pass_name",["binarized","inverted"])
def test_half_pixel_winning_pass_grid(scene,monkeypatch,pass_name):
    import math
    Image.new("RGB",(701,503),"white").save(scene)
    monkeypatch.setattr(ocr,"_candidates",lambda gray:iter([(pass_name,*ocr._binarized_pass(gray,invert=pass_name=="inverted"))]))
    calls=[]
    def words(image):
        calls.append(image.size);conf=30 if image.size==(701,503) else 96
        return [word("half",21,y=41,width=20,height=10,conf=conf),word("pixel",46,y=41,width=20,height=10,conf=conf)]
    monkeypatch.setattr(ocr,"_extract_words",words)
    for limit,policy in [(math.nextafter(.5,0.),"exceeds_limit"),(.5,"within_limit"),(math.nextafter(.5,1.),"within_limit")]:
        result=locate_text(scene,"half pixel",max_gap_ratio=limit)
        m=result["matches"][0]
        assert result["ocr_pass"]==pass_name and m["gap_ratio"]==.5 and m["gap_policy"]==policy
        assert m["words"][0]["bbox"]==[10.5/701,20.5/503,20.5/701,25.5/503]
    assert calls==[(701,503),(1402,1006)]*3


def test_equal_centers_and_maximum_across_pairs(scene,monkeypatch):
    Image.new("RGB",(700,101),"white").save(scene)
    monkeypatch.setattr(ocr,"_extract_words",lambda image:[word("X",25,y=10,width=6,height=8),word("Y",23,y=17,width=10,height=8)])
    m=locate_text(scene,"X Y",max_gap_ratio=1)["matches"][0]
    assert m["status"]=="located" and m["gap_ratio"] is None and m["gap_policy"]=="not_measured"
    monkeypatch.setattr(ocr,"_extract_words",lambda image:[word("X",10),word("Y",40),word("Z",65)])
    assert locate_text(scene,"X Y Z")["matches"][0]["gap_ratio"]==.5


def test_never_snap_non_grid_or_nonrectangular_extent(scene):
    # Protect the projection boundary from a future unsupported mapper.
    # Preserve actual located geometry, do not snap it to the nearest grid.
    for quad in ([[10.25/400,20/200],[30.25/400,20/200],[30.25/400,40/200],[10.25/400,40/200]],
                 [[10/400,20/200],[30/400,21/200],[30/400,40/200],[10/400,39/200]]):
        d=extract(scene,modules=["ocr"],ocr_word_extents=True,ocr_order="engine")
        w=d.get("ocr").data["word_extents"][0];w["quad"]=quad
        w["bbox"]=[min(v[0] for v in quad),min(v[1] for v in quad),max(v[0] for v in quad),max(v[1] for v in quad)]
        m=project_text_locations(d,("Café","menu:"),8,1)["matches"][0]
        assert m["status"]=="located" and m["gap_ratio"] is None and m["gap_policy"]=="not_measured"
        assert m["words"][0]["quad"]==quad


def test_schema_blocks_impossible_states(scene,monkeypatch):
    import copy
    located=locate_text(scene,"Café menu:",max_gap_ratio=1)
    invalid=copy.deepcopy(located);invalid["matches"][0]["words"][0]["unrelated_text"]="secret"
    with pytest.raises(jsonschema.ValidationError):schema(invalid)
    invalid=copy.deepcopy(located);invalid["matches"][0]["reason"]="wrong"
    with pytest.raises(jsonschema.ValidationError):schema(invalid)
    invalid=copy.deepcopy(located);invalid["reason"]="wrong"
    with pytest.raises(jsonschema.ValidationError):schema(invalid)
    monkeypatch.setattr(ocr,"_extract_words",lambda image:[word("zero",10,width=0)])
    unlocated=schema(locate_text(scene,"zero",max_gap_ratio=1))
    for prop,value in [("bbox",[0.,0.,1.,1.]),("words",located["matches"][0]["words"]),("gap_ratio",1.),("gap_policy","within_limit")]:
        invalid=copy.deepcopy(unlocated);invalid["matches"][0][prop]=value
        with pytest.raises(jsonschema.ValidationError):schema(invalid)
    monkeypatch.setattr(ocr,"pytesseract",None)
    unavailable=schema(locate_text(scene,"zero"))
    for prop in ("observed_match_count","matches_truncated","ocr_word_count","word_boxes_count","word_boxes_truncated","ocr_confidence","ocr_pass","numeric_disagreements"):
        invalid=copy.deepcopy(unavailable);invalid[prop]=located[prop]
        with pytest.raises(jsonschema.ValidationError):schema(invalid)


def test_duplicate_query_rejected_and_unavailable_crop_text(scene,capsys,monkeypatch):
    with pytest.raises(SystemExit) as exc:
        main(["/missing","--locate-text","first","--locate-text","second"])
    assert exc.value.code==2 and "exactly one query" in capsys.readouterr().err
    monkeypatch.setattr(ocr,"pytesseract",None)
    assert main([str(scene),"--locate-text","first","--crop","0","0",".5",".5"])==0
    text=capsys.readouterr().out
    assert text.count("OCR unavailable:")==1 and "region:" in text


def test_text_batch_order_parity_one_extraction_and_independent_results(scene, monkeypatch):
    from copy import deepcopy
    from blindsight import locate_text_batch
    from blindsight import extractor

    queries = ["Café menu:", "missing", "  Café\u2003menu: ", "Café", "menu:"]
    options = {"crop": (0, .05, 1, 1), "max_gap_ratio": 1, "match_limit": 1}
    expected = [locate_text(scene, query, **options) for query in queries]
    counts = {"load": 0, "ocr": 0}
    old_load, old_ocr = extractor._load_ocr_context, ocr._extract_words

    def load(*args, **kwargs):
        counts["load"] += 1
        return old_load(*args, **kwargs)

    def read(*args, **kwargs):
        counts["ocr"] += 1
        return old_ocr(*args, **kwargs)

    monkeypatch.setattr(extractor, "_load_ocr_context", load)
    monkeypatch.setattr(ocr, "_extract_words", read)
    result = locate_text_batch(scene, queries, **options)
    assert counts == {"load": 1, "ocr": 1}
    assert result == {"results": expected}
    jsonschema.validate(result, OUTPUT_SCHEMAS["locate_text_batch"])
    assert "private-other" not in json.dumps(result)
    assert result["results"][0]["matches_truncated"]
    after = deepcopy(result["results"][2])
    result["results"][0]["matches"][0]["words"][0]["quad"][0][0] = -1
    result["results"][0]["matches"][0]["words"][0]["bbox"][0] = -1
    result["results"][0]["region"]["box_pixels"][0] = 999
    assert result["results"][2] == after


def test_text_batch_cap_unlocated_overlap_and_recovery(scene, monkeypatch):
    from blindsight import locate_text_batch
    calls = []

    def words(image):
        calls.append(image.size)
        conf = 20 if len(calls) == 1 else 96
        return [word("filler", 10, line=i, conf=conf) for i in range(1998)] + [
            word("A", 10, line=2000, conf=conf),
            word("A", 35, line=2000, conf=conf),
            word("A", 60, line=2000, conf=conf),
            word("TailMarker", 90, line=2001, conf=conf),
        ]

    monkeypatch.setattr(ocr, "_extract_words", words)
    monkeypatch.setattr(ocr, "_candidates", lambda gray: iter([
        ("binarized", Image.new("RGB", (400, 200)), lambda x, y: (x, y))
    ]))
    r = locate_text_batch(scene, ["A A", "TailMarker", "filler", "filler", "missing"],
                          match_limit=2, max_gap_ratio=1)
    assert len(calls) == 2  # normal winning-pass recovery, not one call per query
    jsonschema.validate(r, OUTPUT_SCHEMAS["locate_text_batch"])
    a, tail, filler, duplicate, missing = r["results"]
    assert a["observed_match_count"] == 2 and a["word_boxes_count"] == 2000
    assert a["word_boxes_truncated"] and a["ocr_pass"] == "binarized"
    assert [m["status"] for m in a["matches"]] == ["located", "unlocated"]
    assert tail["observed_match_count"] == 1 and tail["matches"][0]["reason"] == "word_link_unavailable"
    assert filler == duplicate and filler["matches_truncated"]
    assert missing["status"] == "observed" and missing["observed_match_count"] == 0


@pytest.mark.parametrize("queries,match_limit,gap", [
    (None, 8, None), ([], 8, None), ("literal", 8, None), (("literal",), 8, None),
    ({"query": "literal"}, 8, None), (["x"] * 9, 8, None), (["ok", 123], 8, None),
    (["ok", "  "], 8, None), (["ok", "x" * 513], 8, None), (["ok", "\ud800"], 8, None),
    (["ok", "x\x00y"], 8, None), (["ok", " ".join(["x"] * 33)], 8, None),
    (["ok"], 0, None), (["ok"], 33, None), (["ok"], True, None),
    (["ok"], 8, -1), (["ok"], 8, True), (["ok"], 8, float("nan")),
    ([" ".join(["x"] * 32), " ".join(["x"] * 9)], 25, None),  # 1,025 slots
])
def test_text_batch_invalid_preflight_before_any_source(queries, match_limit, gap, monkeypatch):
    from blindsight import locate_text_batch
    from blindsight import text_locations

    def not_called(*args, **kwargs):
        raise AssertionError("source work on invalid batch")

    monkeypatch.setattr(text_locations, "extract", not_called)
    monkeypatch.setattr(mcp_server, "_source_bytes", not_called)
    with pytest.raises(SelectionError):
        locate_text_batch("/missing", queries, match_limit=match_limit, max_gap_ratio=gap)
    args = {"source": "https://invalid.example/never-read", "queries": queries,
            "match_limit": match_limit, "format": "json"}
    if gap is not None:
        args["max_gap_ratio"] = gap
    with pytest.raises(SelectionError):
        mcp_server._tool_locate_text_batch(args)


def test_text_batch_exact_slot_cap_and_max_queries(scene):
    from blindsight import locate_text_batch
    from blindsight.text_locations import validate_text_queries, MAX_TEXT_BATCH_WORD_SLOTS

    q = ["A B C D"] * 8
    assert sum(map(len, validate_text_queries(q, 32, None))) * 32 == MAX_TEXT_BATCH_WORD_SLOTS == 1024
    assert len(locate_text_batch(scene, q, match_limit=32)["results"]) == 8
    single = locate_text_batch(scene, ["Café"])
    assert single == {"results": [locate_text(scene, "Café")]}
    with pytest.raises(SelectionError, match="1024.*split"):
        validate_text_queries([" ".join(["A"] * 32), " ".join(["B"] * 9)], 25, None)


def test_text_batch_cli_mcp_and_inline_parity(scene, capsys, monkeypatch, tmp_path):
    from blindsight import locate_text_batch

    queries = ["Café menu:", "none", "Café menu:"]
    options = {"match_limit": 2, "max_gap_ratio": 1, "crop": (0, .05, 1, 1)}
    expected = locate_text_batch(scene, queries, **options)
    args = {"source": str(scene), "queries": queries, "format": "json", **options}
    # MCP receives JSON arrays, not tuple crops.
    args["crop"] = list(args["crop"])
    params = {"name": "locate_text_batch", "arguments": args}
    modern = mcp_server._handle_tools_call(params, structured=True, json_only=True)
    legacy = mcp_server._handle_tools_call(params, structured=False, json_only=False)
    assert modern["structuredContent"] == expected == json.loads(legacy["content"][0]["text"])
    assert not modern["isError"] and "structuredContent" not in legacy
    assert json.loads(mcp_server._tool_locate_text_batch(args)) == expected
    assert "Query 3" in mcp_server._tool_locate_text_batch(args | {"format": "text"})
    output = tmp_path / "results.json"
    cmd = [str(scene), "--locate-texts", json.dumps(queries), "--crop", "0", ".05", "1", "1",
           "--text-match-limit", "2", "--text-max-gap-ratio", "1", "-f", "json"]
    assert main(cmd) == 0 and json.loads(capsys.readouterr().out) == expected
    assert main(cmd + ["-o", str(output)]) == 0 and json.loads(output.read_text()) == expected
    capsys.readouterr()
    assert main(cmd[:-2]) == 0 and "Query 3" in capsys.readouterr().out
    original = mcp_server._source_bytes
    calls = []

    def count(source):
        calls.append(source)
        return original(source)

    monkeypatch.setattr(mcp_server, "_source_bytes", count)
    uri = "data:image/png;base64," + base64.b64encode(scene.read_bytes()).decode()
    actual = mcp_server._tool_locate_text_batch(args | {"source": uri}, native=True)
    assert calls == [uri]
    assert actual == {"results": [{**item, "source": item["source"].replace(str(scene), "<data URI>", 1)}
                             for item in expected["results"]]}
    for bad in ({"unknown": True}, {"max_gap_ratio": None}, {"format": "xml"}):
        with pytest.raises(mcp_server.SourceError):
            mcp_server._tool_locate_text_batch(args | bad)
    with pytest.raises(SelectionError):
        mcp_server._tool_locate_text_batch(args | {"crop": [0, 0, 0, 0]})
    assert calls == [uri]
    for value in ("not JSON", "[1]", "[]", '["ok",null]', "[" * 2000 + "]" * 2000, "x" * 65537):
        assert main(["/missing", "--locate-texts", value]) == 2
        capsys.readouterr()
    assert main([str(scene), "--locate-texts", json.dumps(queries), "--ocr-word-extents"]) == 2
    capsys.readouterr()
    assert main(["/missing", "--locate-texts", '["ok"]']) == 1
    capsys.readouterr()
    with pytest.raises(SystemExit):
        main([str(scene), "--locate-texts", '["ok"]', "--locate-texts", '["other"]'])
    invalid = mcp_server._handle_tools_call({"name": "locate_text_batch", "arguments": args | {"format": "text"}},
                                            structured=True, json_only=True)
    assert invalid["isError"] and "structuredContent" not in invalid


def test_text_batch_unavailable_never_fabricates_counts_or_exposes_reader_error(scene, monkeypatch):
    from blindsight import locate_text_batch

    monkeypatch.setattr(ocr, "pytesseract", None)
    result = locate_text_batch(scene, ["first", "second"])
    assert all(item["status"] == "ocr_unavailable" and "observed_match_count" not in item for item in result["results"])
    jsonschema.validate(result, OUTPUT_SCHEMAS["locate_text_batch"])
    monkeypatch.setattr(ocr, "pytesseract", SimpleNamespace(TesseractNotFoundError=OSError))

    def fail(image):
        raise RuntimeError("Failed loading language: unrelated source details")

    monkeypatch.setattr(ocr, "_extract_words", fail)
    result = locate_text_batch(scene, ["first", "second"])
    assert "unrelated source details" not in json.dumps(result)
    assert all(item["status"] == "ocr_unavailable" for item in result["results"])
    jsonschema.validate(result, OUTPUT_SCHEMAS["locate_text_batch"])


def test_text_batch_preserves_existing_selected_raster_metadata(scene, tmp_path, monkeypatch):
    from pathlib import Path
    from blindsight import locate_text_batch

    jpg = tmp_path / "orientation.jpg"
    exif = Image.Exif()
    exif[274] = 6
    Image.new("RGB", (400, 200), "white").save(jpg, exif=exif)
    gif = tmp_path / "later.gif"
    Image.new("RGB", (400, 200), "white").save(
        gif, save_all=True, append_images=[Image.new("RGB", (400, 200), "black")], duration=100)
    tif = tmp_path / "pages.tif"
    Image.new("RGB", (400, 200), "white").save(
        tif, save_all=True, append_images=[Image.new("RGB", (380, 180), "black")], compression="raw")
    icc = Path(__file__).resolve().parents[1] / "examples" / "icc-color" / "swapped.png"
    queries = ["Café", "menu:", "absent"]
    plans = [
        (jpg, {"coordinate_frame": "display", "crop": (.1, 0, .9, 1)}, "source_orientation"),
        (gif, {"frame_index": 1, "crop": (0, .1, 1, .9)}, "source_frame"),
        (tif, {"page_index": 1, "crop": (0, 0, 1, 1)}, "source_page"),
        (icc, {"color_mode": "icc-srgb", "crop": (0, 0, 1, 1)}, "color_view"),
    ]
    for path, options, metadata in plans:
        expected = {"results": [locate_text(path, q, **options) for q in queries]}
        result = locate_text_batch(path, queries, **options)
        assert result == expected
        assert all(metadata in x and "region" in x for x in result["results"])
        args = {**options, "source": str(path), "queries": queries, "format": "json"}
        args["crop"] = list(args["crop"])
        assert mcp_server._tool_locate_text_batch(args, native=True) == result
        jsonschema.validate(result, OUTPUT_SCHEMAS["locate_text_batch"])

    def not_called(*args):
        raise AssertionError("source resolved before selector validation")

    monkeypatch.setattr(mcp_server, "_source_bytes", not_called)
    for options in ({"frame_index": 32}, {"page_index": -1}, {"page_index": 0, "coordinate_frame": "display"},
                    {"coordinate_frame": "unknown"}, {"color_mode": "unknown"}):
        with pytest.raises(SelectionError):
            locate_text_batch("/missing", queries, **options)
        with pytest.raises(SelectionError):
            mcp_server._tool_locate_text_batch({"source": "https://invalid.example", "queries": queries, **options})



def test_text_batch_cli_unicode_envelope_preserves_valid_maximum(scene, capsys):
    from blindsight import locate_text_batch

    queries = ["🐈" * 512] * 8
    encoded = json.dumps(queries)  # escaped surrogate pairs: each code point uses 12 ASCII bytes
    assert 16384 < len(encoded.encode()) < 65536
    assert main([str(scene), "--locate-texts", encoded, "-f", "json"]) == 0
    assert json.loads(capsys.readouterr().out) == locate_text_batch(scene, queries)
    for value in (json.dumps(["🐈" * 513]), " " * 65537 + '["valid"]'):
        assert main(["/missing", "--locate-texts", value]) == 2
        capsys.readouterr()
