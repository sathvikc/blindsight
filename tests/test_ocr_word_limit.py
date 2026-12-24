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
    path = tmp_path / "dense.png"
    Image.new("RGB", (400, 400), "white").save(path)
    monkeypatch.setattr(ocr, "pytesseract", SimpleNamespace(TesseractNotFoundError=OSError))
    monkeypatch.setattr(ocr, "_extract_words", lambda image: [
        dict(text=str(i), conf=95, left=(i % 10)*10, top=(i//10)%300,
             width=8, height=8, line=(1,1,i//10)) for i in range(2001)])
    return str(path)


def test_expanded_evidence_only(scene):
    def get(**kwargs):
        return extract(scene, modules=["ocr"], **kwargs).get("ocr").data
    a,b = get(),get(ocr_word_limit=2000)
    assert a["word_boxes"] == b["word_boxes"][:80]
    assert (a["word_count"],a["word_boxes_count"],a["word_boxes_truncated"]) == (2001,80,True)
    assert (b["word_count"],b["word_boxes_count"],b["word_boxes_truncated"]) == (2001,2000,True)
    excluded = {"word_boxes","word_boxes_count","word_boxes_truncated"}
    assert {k:v for k,v in a.items() if k not in excluded} == {k:v for k,v in b.items() if k not in excluded}
    assert "80 of 2001" in "\n".join(ocr.render(a))


@pytest.mark.parametrize("limit", [79, 2001, True, 80.0, "160", None])
def test_invalid_limit_precedes_image_io(limit):
    with pytest.raises(SelectionError, match="ocr_word_limit"):
        extract("/nonexistent", ocr_word_limit=limit)
    with pytest.raises(SelectionError, match="ocr_word_limit"):
        mcp_server._tool_describe_image({"source": "/nonexistent","ocr_word_limit":limit})


def test_exact_and_empty_limits(scene, monkeypatch):
    original=ocr._extract_words
    monkeypatch.setattr(ocr,"_extract_words", lambda image:original(image)[:80])
    data=extract(scene,modules=["ocr"]).get("ocr").data
    assert data["word_count"] == data["word_boxes_count"] == 80
    assert data["word_boxes_truncated"] is False
    monkeypatch.setattr(ocr,"_extract_words", lambda image:[])
    data=extract(scene,modules=["ocr"]).get("ocr").data
    assert data["word_count"] == data["word_boxes_count"] == 0
    assert data["word_boxes_truncated"] is False


def test_cli_and_mcp_word_limit(scene, capsys):
    args={"source":scene,"modules":["ocr"],"format":"json","ocr_word_limit":120}
    assert main([scene,"-m","ocr","-f","json","--ocr-word-limit","120"]) == 0
    cli=json.loads(capsys.readouterr().out)["modules"]["ocr"]["data"]
    describe=json.loads(mcp_server._tool_describe_image(args))["modules"]["ocr"]["data"]
    crop=json.loads(mcp_server._tool_inspect_region(dict(args,x0=0,y0=0,x1=1,y1=1)))["modules"]["ocr"]["data"]
    assert cli == describe == crop
    assert cli["word_boxes_count"] == 120
