"""MCP pairwise tools never silently ignore an unsupported source selector."""
import pytest

from blindsight import mcp_server


TOOLS = (
    ("locate_image", "query", "reference"),
    ("compare_images", "query", "reference"),
    ("find_occurrences", "query", "reference"),
    ("measure_viewport_overlap", "first", "second"),
)


@pytest.mark.parametrize("tool,first,second", TOOLS)
@pytest.mark.parametrize("selector,value", [
    ("frame_index", 1),
    ("frame_index", -1),
    ("frame_index", False),
    ("frame_index", 0.0),
    ("frame_index", "0"),
    ("frame_index", None),
    ("page_index", 0),
    ("page_index", 1),
    ("page_index", None),
])
def test_pairwise_selector_refuses_before_file_access(monkeypatch,tool,first,second,selector,value):
    def unexpected(_):
        pytest.fail("unsupported selector reached path check")
    monkeypatch.setattr(mcp_server.os.path,"isfile",unexpected)
    req={"name":tool,"arguments":{first:"missing-a",second:"missing-b",selector:value,"format":"json"}}
    for structured,strict in ((False,False),(True,False),(True,True)):
        result=mcp_server._handle_tools_call(req,structured=structured,json_only=strict)
        assert result["isError"] and "structuredContent" not in result
        message=result["content"][0]["text"]
        assert ("frame_index" in message or "frame selection" in message) if selector=="frame_index" else "page selection" in message


@pytest.mark.parametrize("tool,first,second", TOOLS)
def test_explicit_integer_zero_retains_default(monkeypatch,tool,first,second):
    monkeypatch.setattr(mcp_server.os.path,"isfile",lambda _:True)
    result={"status":"abstain","reason":"test"}
    monkeypatch.setattr(mcp_server,tool,lambda *args:result)
    args={first:"a.png",second:"b.png","format":"json"}
    for structured,strict in ((False,False),(True,False),(True,True)):
        a=mcp_server._handle_tools_call({"name":tool,"arguments":args},structured=structured,json_only=strict)
        b=mcp_server._handle_tools_call({"name":tool,"arguments":args|{"frame_index":0}},structured=structured,json_only=strict)
        assert not a["isError"] and a==b


@pytest.mark.parametrize("tool,first,second", TOOLS)
@pytest.mark.parametrize("key,value,message", [
    ("coordinate_frame","display","display coordinates"),
    ("ocr_order","engine","OCR order"),
    ("color_mode","icc-srgb","ICC color conversion"),
])
def test_existing_pairwise_refusals_unchanged(tool,first,second,key,value,message):
    result=mcp_server._handle_tools_call({"name":tool,"arguments":{first:"x",second:"y",key:value}})
    assert result["isError"] and message in result["content"][0]["text"]
