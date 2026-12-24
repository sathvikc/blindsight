import json
from types import SimpleNamespace

import pytest
from PIL import Image
from blindsight import extract, mcp_server
from blindsight.cli import main
from blindsight.extractor import SelectionError
from blindsight.modules import ocr


@pytest.fixture
def scene(tmp_path, monkeypatch):
    path = str(tmp_path / "words.png")
    Image.new("RGB", (400, 200), "white").save(path)
    monkeypatch.setattr(ocr, "pytesseract", SimpleNamespace(TesseractNotFoundError=OSError))
    def words(image):
        return [dict(text="Café", conf=95.125, left=90, top=30, width=40, height=20, line=(1,1,1)),
                dict(text="overlap", conf=96, left=190, top=30, width=40, height=20, line=(1,1,1)),
                dict(text="degenerate", conf=95, left=50, top=50, width=0, height=20, line=(1,1,1))]
    monkeypatch.setattr(ocr, "_extract_words", words)
    return path


def test_opt_in_default_parity_and_crossing(scene):
    baseline = extract(scene, modules=["ocr"]).get("ocr").data
    data = extract(scene, modules=["ocr"], ocr_word_extents=True).get("ocr").data
    extents = data.pop("word_extents")
    assert data == baseline
    assert extents[0] == dict(text="Café", confidence=95.125,
        quad=[[.225,.15],[.325,.15],[.325,.25],[.225,.25]],
        bbox=[.225,.15,.325,.25], within_image=True)
    assert extents[1]["bbox"][0] < .5 < extents[1]["bbox"][2]
    assert extents[2]["quad"] is None and extents[2]["bbox"] is None
    assert not extents[2]["within_image"]
    assert "word extents" not in "\n".join(ocr.render(data))


def test_affine_preserves_fractional_extent_and_does_not_reocr(scene, monkeypatch):
    calls=[]
    def words(image):
        calls.append(image.size)
        return [] if len(calls)==1 else [
            dict(text="A",conf=96.75,left=1,top=2,width=5,height=7,line=(1,1,1)),
            dict(text="B",conf=90,left=4,top=0,width=2,height=3,line=(1,1,1))]
    monkeypatch.setattr(ocr,"_extract_words",words)
    monkeypatch.setattr(ocr,"_candidates",lambda gray: iter([
        ("deskewed", Image.new("RGB",(500,300)), lambda x,y:(.5*x-.25*y-.5,.25*x+.5*y))]))
    result=extract(scene,modules=["ocr"],ocr_word_extents=True).get("ocr").data
    assert calls==[(400,200),(500,300)]
    assert result["pass"]=="deskewed"
    got=result["word_extents"][0]
    assert got["quad"]==[[-.5/400,1.25/200],[2/400,2.5/200],[.25/400,6/200],[-2.25/400,4.75/200]]
    assert got["bbox"]==[-2.25/400,1.25/200,2/400,6/200]
    assert not got["within_image"]


@pytest.mark.parametrize("value", [1,0,"true",None,[],{}])
def test_invalid_before_io(value):
    with pytest.raises(SelectionError,match="ocr_word_extents"):
        extract("/missing",ocr_word_extents=value)
    with pytest.raises(SelectionError,match="ocr_word_extents"):
        mcp_server._tool_describe_image({"source":"/missing","ocr_word_extents":value})


def test_cli_mcp_and_crop(scene,capsys):
    args=dict(source=scene,modules=["ocr"],format="json",ocr_word_extents=True)
    assert main([scene,"-m","ocr","-f","json","--ocr-word-extents"])==0
    cli=json.loads(capsys.readouterr().out)["modules"]["ocr"]["data"]
    mcp=json.loads(mcp_server._tool_describe_image(args))["modules"]["ocr"]["data"]
    region=json.loads(mcp_server._tool_inspect_region(dict(args,x0=0,y0=0,x1=1,y1=1)))
    assert cli==mcp==region["modules"]["ocr"]["data"]
    assert main([scene,"--compare-to",scene,"--ocr-word-extents"])==2
    assert main([scene,"--locate-in",scene,"--ocr-word-extents"])==2
    assert "Café" in "\n".join(ocr.render(cli))


def test_empty_and_cap(scene,monkeypatch):
    monkeypatch.setattr(ocr,"_candidates",lambda gray: iter([]))
    monkeypatch.setattr(ocr,"_extract_words",lambda image: [])
    assert extract(scene,modules=["ocr"],ocr_word_extents=True).get("ocr").data["word_extents"]==[]
    monkeypatch.setattr(ocr,"_extract_words",lambda image: [
        dict(text=str(i),conf=90,left=1,top=2,width=3,height=4,line=(1,1,i)) for i in range(2001)])
    result=extract(scene,modules=["ocr"],ocr_word_extents=True,ocr_word_limit=2000).get("ocr").data
    assert len(result["word_extents"])==len(result["word_boxes"])==2000
    assert result["word_count"]==2001
