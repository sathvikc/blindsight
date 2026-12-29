"""Cell reading is optional without changing the existing grid detector."""
import json
from types import SimpleNamespace

import pytest
from PIL import Image

from blindsight import extract, extractor, mcp_server
from blindsight.cli import main
from blindsight.context import ImageContext
from blindsight.modules import ocr, tables
from test_tables import _ruled_table


@pytest.fixture
def image(tmp_path):
    path = tmp_path / "table.png"
    _ruled_table([["Name", "Cost"], ["Alex", "20"], ["Sam", "30"]]).save(path)
    return path


def test_geometry_opt_out_and_explicit_true_unchanged(image, monkeypatch):
    calls = []
    def reader(ctx, box, ys, xs, w, h):
        calls.append(box)
        return [["text"] * (len(xs) - 1) for _ in range(len(ys) - 1)]
    monkeypatch.setattr(tables, "_cell_texts", reader)
    omitted = extract(image, modules=["tables"])
    explicit = extract(image, modules=["tables"], table_text=True)
    skipped = extract(image, modules=["tables"], table_text=False)
    assert omitted.to_json() == explicit.to_json()
    assert omitted.to_text() == explicit.to_text()
    assert len(calls) == 2
    old = omitted.get("tables").data
    new = skipped.get("tables").data
    assert old["count"] == 1
    assert new == {"count": old["count"], "tables": [{**row, "cells": None} for row in old["tables"]],
                   "cell_text_status": "not_requested"}
    assert "cell text: not requested" in skipped.to_text()
    assert "OCR missing or failed" not in skipped.to_text()


def test_missing_reader_and_zero_candidates_distinct(image, tmp_path, monkeypatch):
    monkeypatch.setattr(tables, "pytesseract", None)
    omitted = extract(image, modules=["tables"])
    skipped = extract(image, modules=["tables"], table_text=False)
    assert "OCR missing or failed" in omitted.to_text()
    assert skipped.get("tables").data["cell_text_status"] == "not_requested"
    assert "cell text: not requested" in skipped.to_text()
    blank = tmp_path / "blank.png"
    Image.new("RGB", (100, 100), "white").save(blank)
    d = extract(blank, modules=["tables"], table_text=False)
    assert d.get("tables").data == {"count": 0, "tables": [], "cell_text_status": "not_requested"}
    assert "count: 0" in d.to_text() and "cell text: not requested" in d.to_text()


def test_unavailable_table_module_stays_unavailable(image, monkeypatch):
    monkeypatch.setattr(tables, "cv2", None)
    d = extract(image, modules=["tables"], table_text=False)
    assert not d.get("tables").available
    assert d.get("tables").data == {}
    assert "unavailable" in d.to_text()


def test_mixed_ocr_and_plugin_context_stay_unchanged(image, monkeypatch):
    def general(ctx):
        assert isinstance(ctx, ImageContext)
        return {"observed": "text"}
    def plugin(ctx):
        assert isinstance(ctx, ImageContext)
        return {"result": 1}
    p = SimpleNamespace(NAME="example", TITLE="Example", run=plugin, render=lambda data: [str(data["result"])])
    monkeypatch.setattr(extractor, "load_registry", lambda **kwargs: [ocr, tables, p])
    monkeypatch.setattr(ocr, "run", general)
    monkeypatch.setattr(tables, "_cell_texts", lambda *a: None)
    a = extract(image, modules=["tables", "ocr", "example"], enable_plugins=True)
    b = extract(image, modules=["tables", "ocr", "example"], enable_plugins=True, table_text=False)
    assert a.get("ocr").data == b.get("ocr").data == {"observed": "text"}
    assert a.get("example").data == b.get("example").data == {"result": 1}
    assert b.get("tables").data["cell_text_status"] == "not_requested"


@pytest.mark.parametrize("value", [None, 0, 1, "false", [], {}])
def test_invalid_boolean_before_io(value, monkeypatch):
    def bomb(*a, **kw):
        pytest.fail("source access before validation")
    monkeypatch.setattr(extractor, "load_context", bomb)
    monkeypatch.setattr(mcp_server, "_source_bytes", bomb)
    with pytest.raises(ValueError, match="boolean"):
        extract("not-a-path", modules=["tables"], table_text=value)
    for name in ("describe_image", "inspect_region"):
        r = mcp_server._handle_tools_call({"name": name, "arguments": {"source": "not-a-path", "modules": ["tables"], "table_text": value, "x0": 0, "y0": 0, "x1": 1, "y1": 1}})
        assert r["isError"] and "boolean" in r["content"][0]["text"]


def test_missing_table_and_fake_same_name_before_io(monkeypatch):
    def bomb(*a, **kw):
        pytest.fail("source access before validation")
    monkeypatch.setattr(extractor, "load_context", bomb)
    monkeypatch.setattr(mcp_server, "_source_bytes", bomb)
    with pytest.raises(ValueError, match="built-in tables"):
        extract("not-a-path", modules=["colors"], table_text=False)
    r = mcp_server._handle_tools_call({"name": "describe_image", "arguments": {"source": "not-a-path", "modules": ["colors"], "table_text": False}})
    assert r["isError"] and "built-in tables" in r["content"][0]["text"]
    fake = SimpleNamespace(NAME="tables", TITLE="Fake", run=bomb)
    monkeypatch.setattr(extractor, "load_registry", lambda **kw: [fake])
    with pytest.raises(ValueError, match="built-in tables"):
        extract("not-a-path", modules=["tables"], table_text=False)


@pytest.mark.parametrize("options", [["--locate-text", "x"], ["--locate-texts", '["x"]'], ["--compare-to", "x"], ["--compare-pixels-to", "x"], ["--locate-in", "x"], ["--find-occurrences-in", "x"], ["--overlap-with", "x"], ["--measure-color", "#ffffff"], ["--measure-colors", "[]"], ["--measure-color-runs", "{}"], ["--measure-color-connectivity", "{}"], ["--measure-color-palette"], ["--map-region", "0", "0", "1", "1"], ["--measure-retention", "0", "0", "1", "1"]])
def test_cli_other_modes_refuse_pre_io(options, capsys):
    with pytest.raises(SystemExit) as err:
        main(["not-a-path", *options, "--no-table-text"])
    assert err.value.code == 2
    assert "only for ordinary extraction" in capsys.readouterr().err


def test_cli_mcp_table_only_crop_and_json(image, monkeypatch, capsys):
    def bomb(*a, **kw):
        pytest.fail("table cell reader invoked")
    monkeypatch.setattr(tables, "_cell_texts", bomb)
    opts = [str(image), "-m", "tables", "--no-table-text", "-f", "json", "--crop", "0", "0", "1", "1"]
    assert main(opts) == 0
    cli = json.loads(capsys.readouterr().out)
    args = {"source": str(image), "modules": ["tables"], "table_text": False, "format": "json", "x0": 0, "y0": 0, "x1": 1, "y1": 1}
    r = mcp_server._handle_tools_call({"name": "inspect_region", "arguments": args}, structured=True, json_only=True)
    assert cli == r["structuredContent"]
    assert cli["modules"]["tables"]["data"]["cell_text_status"] == "not_requested"
    r = mcp_server._handle_tools_call({"name": "describe_image", "arguments": args})
    assert json.loads(r["content"][0]["text"])["modules"]["tables"]["data"]["cell_text_status"] == "not_requested"
    assert main(["not-a-path", "--no-table-text", "-m", "colors"]) == 2
    assert "built-in tables" in capsys.readouterr().err


@pytest.mark.parametrize("name", ["read_text", "locate_text", "locate_text_batch", "compare_pixel_changes", "measure_color_regions", "capabilities"])
def test_mcp_unrelated_tool_rejects_table_control_before_io(name, monkeypatch):
    monkeypatch.setattr(mcp_server, "_source_bytes", lambda *a: pytest.fail("unexpected source"))
    r = mcp_server._handle_tools_call({"name": name, "arguments": {"table_text": False, "source": "missing"}})
    assert r["isError"] and "only by describe_image and inspect_region" in r["content"][0]["text"]
