"""Native MCP evidence and negotiated schema compatibility."""
from __future__ import annotations

import copy
import io
import json
from pathlib import Path

import jsonschema
import pytest
from PIL import Image, ImageDraw

from blindsight import mcp_server


def _initialize(version="2025-06-18"):
    return {"jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": {"protocolVersion": version, "capabilities": {},
                       "clientInfo": {"name": "test", "version": "1"}}}


def _call(tool, **args):
    return {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
            "params": {"name": tool, "arguments": args}}


def _exchange(*messages):
    output = io.StringIO()
    mcp_server.serve(io.StringIO("".join(json.dumps(m) + "\n" for m in messages)), output)
    return [json.loads(line)["result"] for line in output.getvalue().splitlines()]


_LIST = {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}
_ROOT = Path(__file__).resolve().parents[1]
_IMG = _ROOT / "examples" / "images"
_VIEW = _ROOT / "examples" / "viewport-overlap"


@pytest.fixture
def cases(tmp_path):
    panel = Image.open(_IMG / "app_ui.png").convert("RGB")
    crop = panel.crop((30, 40, min(240, panel.width), min(260, panel.height)))
    q = tmp_path / "patch.png"
    crop.save(q)
    blank = tmp_path / "blank.png"
    Image.new("RGB", (400, 300), "white").save(blank)
    rgba = tmp_path / "alpha.png"
    Image.new("RGBA", (30, 20), (0, 0, 255, 0)).save(rgba)
    gif = tmp_path / "animation.gif"
    Image.new("RGB", (40, 30), "red").save(gif, save_all=True,
        append_images=[Image.new("RGB", (40, 30), "blue")], duration=50, loop=1)
    jpeg = tmp_path / "oriented.jpg"
    exif = Image.Exif()
    exif[274] = 6
    panel.save(jpeg, exif=exif)
    cap = tmp_path / "cap.png"
    im = Image.new("RGB", (40, 40), "white")
    draw = ImageDraw.Draw(im)
    for y in range(0, 40, 3):
        for x in range(0, 40, 3):
            draw.point((x, y), "black")
    im.save(cap)
    local = lambda path: str(path)
    return [
        ("describe_image", {"source": local(_IMG / "qr_code.png"), "modules": ["codes"]}),
        ("describe_image", {"source": local(rgba), "modules": ["stats"]}),
        ("locate_text_batch", {"source": local(blank), "queries": ["missing", "missing"]}),
        ("describe_image", {"source": local(gif), "frame_index": 1, "modules": ["stats"]}),
        ("describe_image", {"source": local(jpeg), "coordinate_frame": "display", "modules": ["stats"]}),
        ("inspect_region", {"source": local(jpeg), "coordinate_frame": "display", "modules": ["stats"],
                            "x0": .1, "y0": .2, "x1": .8, "y1": .9}),
        ("locate_image", {"query": local(q), "reference": local(_IMG / "app_ui.png")}),
        ("locate_image", {"query": local(blank), "reference": local(_IMG / "app_ui.png")}),
        ("compare_images", {"query": local(q), "reference": local(_IMG / "app_ui.png")}),
        ("compare_images", {"query": local(blank), "reference": local(_IMG / "app_ui.png")}),
        ("compare_pixel_changes", {"first": local(blank), "second": local(blank)}),
        ("compare_pixel_changes", {"first": local(cap), "second": local(cap), "crop": [.1,.1,.9,.9]}),
        ("compare_pixel_changes", {"first": local(blank), "second": local(rgba)}),
        ("find_occurrences", {"query": local(q), "reference": local(_IMG / "app_ui.png")}),
        ("find_occurrences", {"query": local(blank), "reference": local(_IMG / "app_ui.png")}),
        ("measure_viewport_overlap", {"first": local(_VIEW / "first.png"), "second": local(_VIEW / "second.png")}),
        ("measure_viewport_overlap", {"first": local(_VIEW / "first.png"), "second": local(_VIEW / "first.png")}),
        ("measure_viewport_overlap", {"first": local(_VIEW / "first.png"), "second": local(blank)}),
        ("measure_color_regions", {"source": local(blank), "color": "#ffffff"}),
        ("measure_color_regions", {"source": local(blank), "color": "#010203"}),
        ("measure_color_regions", {"source": local(cap), "color": "#000000"}),
        ("measure_color_regions", {"source": local(gif), "color": "#000000"}),
        ("measure_color_regions", {"source": local(blank), "color": "#ffffff", "crop": [.1, .2, .8, .9]}),
        ("measure_color_regions", {"source": local(blank), "color": "#010203", "crop": [.1, .2, .8, .9]}),
        ("measure_color_regions", {"source": local(cap), "color": "#000000", "crop": [0, 0, 1, 1]}),
        ("measure_color_regions", {"source": local(gif), "color": "#000000", "crop": [0, 0, 1, 1]}),
        ("measure_color_regions_batch", {"source": local(blank), "queries": [{"color": "#ffffff"}, {"color": "#010203", "crop": [.1, .2, .8, .9]}]}),
        ("measure_color_runs", {"source": local(blank), "color": "#ffffff", "axis": "rows", "positions": [0, 2, 0]}),
        ("measure_color_runs", {"source": local(gif), "color": "#ffffff", "axis": "columns", "positions": [0]}),
        ("measure_color_connectivity", {"source": local(blank), "color": "#ffffff", "points": [[0,0],[1,2],[0,0]]}),
        ("measure_color_connectivity", {"source": local(blank), "color": "#000000", "points": [[0,0]]}),
        ("measure_color_connectivity", {"source": local(gif), "color": "#ffffff", "points": [[0,0]]}),
        ("measure_color_palette", {"source": local(blank)}),
        ("measure_color_palette", {"source": local(cap), "limit": 1, "crop": [.1,.1,.9,.9]}),
        ("measure_color_palette", {"source": local(gif)}),
        ("measure_color_regions_batch", {"source": local(gif), "queries": [{"color": "#000000"}, {"color": "#ffffff"}]}),
    ]


def test_schema_and_native_evidence_roundtrip(monkeypatch, cases):
    monkeypatch.setattr(mcp_server, "_JSON_ONLY", True)
    _, tools, *results = _exchange(_initialize(), _LIST, *(_call(name, **args) for name, args in cases))
    schemas = {t["name"]: t["outputSchema"] for t in tools["tools"] if "outputSchema" in t}
    assert set(schemas) == {"describe_image", "inspect_region", "locate_text", "locate_text_batch", "locate_image", "compare_images", "compare_pixel_changes",
                            "find_occurrences", "measure_viewport_overlap", "measure_color_regions", "measure_color_regions_batch", "measure_color_runs", "measure_color_connectivity", "measure_color_palette", "map_region", "measure_region_retention"}
    for schema in schemas.values():
        jsonschema.Draft202012Validator.check_schema(schema)
    for (name, args), result in zip(cases, results):
        assert result["isError"] is False, (name, result)
        data = result["structuredContent"]
        assert data == json.loads(result["content"][0]["text"])
        jsonschema.validate(data, schemas[name])
        bad = copy.deepcopy(data)
        if "status" in bad:
            bad["status"] = "invented"
        else:
            bad["width"] = "unknown"
        with pytest.raises(jsonschema.ValidationError):
            jsonschema.validate(bad, schemas[name])
    # Assert the fixtures actually covered the status variants rather than
    # accidentally testing only abstentions.
    statuses = {}
    for (name, _), result in zip(cases, results):
        statuses.setdefault(name, set()).add(result["structuredContent"].get("status"))
    assert statuses["locate_image"] == {"mapped", "abstain"}
    assert statuses["compare_images"] == {"compared", "abstain"}
    assert statuses["compare_pixel_changes"] == {"compared", "abstain"}
    assert "matches" in statuses["find_occurrences"]
    assert statuses["find_occurrences"] & {"abstain", "no_match"}
    assert statuses["measure_viewport_overlap"] == {"aligned", "identical_raster", "abstain"}
    assert statuses["measure_color_regions"] == {"measured", "no_match", "component_cap", "abstain"}


@pytest.mark.parametrize("version", ["2025-03-26", "2024-11-05", None])
def test_legacy_is_unchanged_even_in_json_only_mode(monkeypatch, version):
    monkeypatch.setattr(mcp_server, "_JSON_ONLY", True)
    args = {"source": str(_IMG / "qr_code.png"), "modules": ["codes"]}
    messages = ([_initialize(version)] if version else []) + [_LIST, _call("describe_image", **args),
                                               _call("describe_image", **args, format="json")]
    tools, text, data = _exchange(*messages)[-3:]
    assert tools["tools"] == mcp_server._TOOLS
    assert "structuredContent" not in text and "structuredContent" not in data
    assert text["content"][0]["text"].startswith("=== IMAGE DESCRIPTOR")
    assert json.loads(data["content"][0]["text"])["modules"]["codes"]["available"]


def test_modern_default_text_unchanged_and_json_is_native(monkeypatch):
    monkeypatch.setattr(mcp_server, "_JSON_ONLY", False)
    args = {"source": str(_IMG / "qr_code.png"), "modules": ["codes"]}
    _, tools, text, json_result = _exchange(_initialize(), _LIST,
        _call("describe_image", **args), _call("describe_image", **args, format="json"))
    old_text, old_json = _exchange(_call("describe_image", **args),
                                   _call("describe_image", **args, format="json"))
    assert text == old_text
    assert tools["tools"] == mcp_server._TOOLS
    assert {k: v for k, v in json_result.items() if k != "structuredContent"} == old_json
    assert json_result["structuredContent"] == json.loads(old_json["content"][0]["text"])


def test_strict_errors_text_only_tools_and_session_isolation(monkeypatch):
    monkeypatch.setattr(mcp_server, "_JSON_ONLY", True)
    args = {"source": str(_IMG / "qr_code.png"), "modules": ["codes"]}
    _, listed, *replies = _exchange(_initialize("unknown-version"), _LIST,
        _call("describe_image", **args, format="text"),
        _call("describe_image", **args, max_chars=50),
        _call("describe_image", source="/missing"),
        _call("measure_color_regions", source=args["source"], color="red"),
        _call("read_text", source=args["source"]), _call("capabilities"))
    for result in replies[:4]:
        assert result["isError"] is True and "structuredContent" not in result
    assert all(not r["isError"] and "structuredContent" not in r for r in replies[4:])
    desc = next(t for t in listed["tools"] if t["name"] == "describe_image")
    assert "max_chars" not in desc["inputSchema"]["properties"]
    assert desc["inputSchema"]["properties"]["format"]["enum"] == ["json"]
    # No global negotiated state leaks into the next stdio connection.
    assert _exchange(_LIST)[0]["tools"] == mcp_server._TOOLS


def test_truncation_unavailable_and_json_strictness(monkeypatch):
    from types import SimpleNamespace
    from blindsight.modules import ocr

    monkeypatch.setattr(mcp_server, "_JSON_ONLY", True)
    monkeypatch.setattr(ocr, "pytesseract", SimpleNamespace(TesseractNotFoundError=OSError))
    monkeypatch.setattr(ocr, "_extract_words", lambda image: [
        dict(text="Café", conf=95, left=i % 10 * 10, top=i // 10 * 12,
             width=8, height=10, line=(1, 1, i // 10)) for i in range(100)])
    args = {"source": str(_IMG / "receipt.png"), "modules": ["ocr"], "ocr_word_extents": True}
    _, result = _exchange(_initialize(), _call("describe_image", **args))
    data = result["structuredContent"]["modules"]["ocr"]["data"]
    assert data["word_boxes_truncated"] is True and data["word_boxes_count"] == 80
    assert len(data["word_extents"]) == 80 and data["word_boxes"][0]["text"] == "Café"
    assert result["structuredContent"] == json.loads(result["content"][0]["text"])
    monkeypatch.setattr(ocr, "pytesseract", None)
    _, unavailable = _exchange(_initialize(), _call("describe_image", **args))
    module = unavailable["structuredContent"]["modules"]["ocr"]
    assert not module["available"] and isinstance(module["note"], str)
    assert "colors" not in unavailable["structuredContent"]["modules"]

    # A rogue plugin or future module must not turn structured JSON into
    # invalid wire JSON; legacy behavior is not changed in this release.
    monkeypatch.setitem(mcp_server._TOOL_HANDLERS, "describe_image",
                        lambda args, native=False: {"modules": {"broken": {"data": {"bad": float("nan")}}}})
    _, error = _exchange(_initialize(), _call("describe_image", **args))
    assert error["isError"] and "structuredContent" not in error



def test_invalid_module_payload_is_not_advertised_as_evidence(monkeypatch):
    from blindsight.modules import codes

    monkeypatch.setattr(mcp_server, "_JSON_ONLY", True)
    monkeypatch.setattr(codes, "run", lambda ctx: ["not a module data object"])
    args = {"source": str(_IMG / "qr_code.png"), "modules": ["codes"], "format": "json"}
    _, result = _exchange(_initialize(), _call("describe_image", **args))
    assert result["isError"] and "structuredContent" not in result
    legacy = _exchange(_call("describe_image", **args))[0]
    assert not legacy["isError"]
    assert json.loads(legacy["content"][0]["text"])["modules"]["codes"]["data"] == ["not a module data object"]
