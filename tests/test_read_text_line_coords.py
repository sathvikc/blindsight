"""The read_text position handoff must preserve existing JSON line fractions."""
import pytest
from PIL import Image
from blindsight import mcp_server
from blindsight.descriptor import ImageDescriptor, ModuleResult


def response(source, **options):
    message={"jsonrpc":"2.0","id":1,"method":"tools/call",
             "params":{"name":"read_text","arguments":{"source":str(source),**options}}}
    return mcp_server.handle_message(message,protocol_version="2025-06-18")["result"]


@pytest.mark.parametrize("box", [
    {"x0":.122,"y0":.345,"x1":.128,"y1":.349},
    {"x0":.001,"y0":.0,"x1":.999,"y1":1.0},
    {"x0":.1,"y0":.2,"x1":.5,"y1":.6},
    {"x0":-.001,"y0":.101,"x1":.999,"y1":1.001},
])
def test_read_text_preserves_intrinsic_line_boxes(monkeypatch,box):
    # Existing rounded line_boxes, including approximate/out-of-bounds raw
    # geometry. The formatter never pads, clamps or makes new evidence.
    data={"word_count":1,"confidence":80.0,"pass":"original",
          "paragraphs":[["sample"]],"line_boxes":[{"text":"sample",**box}]}
    desc=ImageDescriptor("sample.png",1700,2200,[ModuleResult("ocr","OCR",True,data)])
    monkeypatch.setattr(mcp_server,"_extract_from_source",lambda *args,**opts:desc)
    plain=response("sample.png")
    for strict in (False,True):
        monkeypatch.setattr(mcp_server,"_JSON_ONLY",strict)
        result=response("sample.png",include_positions=True)
        assert not result["isError"] and "structuredContent" not in result
        actual=result["content"][0]["text"]
        expected=f'({box["x0"]:.3f},{box["y0"]:.3f})-({box["x1"]:.3f},{box["y1"]:.3f}) "sample"'
        assert actual.endswith(expected)
        assert actual.split("\n--- line positions",1)[0].rstrip("\n")==plain["content"][0]["text"]
        assert response("sample.png")==plain


def test_positions_round_trip_into_actual_crop(monkeypatch,tmp_path):
    path=tmp_path/"sample.png";Image.new("RGB",(1700,2200),"white").save(path)
    from blindsight.modules import ocr
    data={"word_count":1,"confidence":80.0,"pass":"original","paragraphs":[["sample"]],
          "line_boxes":[{"text":"sample","x0":.122,"y0":.345,"x1":.128,"y1":.349}]}
    monkeypatch.setattr(ocr,"run",lambda _:data)
    # Use the real read_text and inspect_region paths; the frozen real-image
    # study separately exercises the actual OCR engine and observed boxes.
    result=response(path,include_positions=True)
    import re
    line=result["content"][0]["text"].splitlines()[-1]
    values=list(map(float,re.findall(r"\d+\.\d+",line)))
    assert len(values)==4
    args={"source":str(path),"modules":["stats"],"format":"json",**dict(zip(("x0","y0","x1","y1"),values))}
    crop=mcp_server._handle_tools_call({"name":"inspect_region","arguments":args},structured=True)
    assert not crop["isError"]
    assert crop["structuredContent"]["region"]["box_pixels"]==[207,759,218,768]
