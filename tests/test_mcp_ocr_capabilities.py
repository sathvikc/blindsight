"""Distinguish missing Python support from a missing external reader."""
from __future__ import annotations

import io
import json
import sys
import types

import pytest
from PIL import Image, ImageDraw

from blindsight import mcp_server
from blindsight.modules import ocr


def exchange(*tools):
    requests = [
        {"jsonrpc": "2.0", "id": number, "method": "tools/call",
         "params": {"name": name, "arguments": args}}
        for number, (name, args) in enumerate(tools, start=1)
    ]
    stream = io.StringIO()
    assert mcp_server.serve(io.StringIO("".join(json.dumps(r) + "\n" for r in requests)), stream) == 0
    results = [json.loads(line)["result"] for line in stream.getvalue().splitlines()]
    assert all(not result["isError"] for result in results)
    return [result["content"][0]["text"] for result in results]


def row(text, module):
    return next(line.strip() for line in text.splitlines() if line.strip().split()[:1] == [module])


def test_missing_python_wrapper_is_not_a_missing_system_binary(monkeypatch):
    monkeypatch.setattr(ocr, "pytesseract", None)
    [cap] = exchange(("capabilities", {}))
    assert "ocr extra from this project's checkout or a trusted local wheel" in row(cap, "ocr") and "UNAVAILABLE" in row(cap, "ocr")
    assert "needs the tesseract binary" not in row(cap, "ocr").lower()
    assert "grid geometry" in row(cap, "tables") and "available" in row(cap, "tables")


def test_missing_zxing_has_qualified_local_install_hint(monkeypatch):
    monkeypatch.setitem(sys.modules, "zxingcpp", None)
    [cap] = exchange(("capabilities", {}))
    notice = row(cap, "codes")
    assert "codes extra from this project's checkout or a trusted local wheel" in notice
    assert "opencv default" in notice and "blindsight[" not in notice


def test_version_probe_error_does_not_assert_binary_is_missing(monkeypatch):
    def cannot_read_version():
        raise RuntimeError("broken version output")
    fake = types.SimpleNamespace(get_tesseract_version=cannot_read_version, TesseractNotFoundError=FileNotFoundError)
    monkeypatch.setattr(ocr, "pytesseract", fake)
    [cap] = exchange(("capabilities", {}))
    assert "could not verify Tesseract version" in row(cap, "ocr")
    assert "needs the tesseract binary" not in row(cap, "ocr").lower()


def test_missing_executable_preserves_independent_grid_geometry(tmp_path, monkeypatch):
    # Point the real installed wrapper at a missing file; never uninstall or move Tesseract.
    if ocr.pytesseract is None:
        pytest.skip("requires OCR Python extra (but not a working executable)")
    monkeypatch.setattr(ocr.pytesseract.pytesseract, "tesseract_cmd", str(tmp_path / "not-installed"))
    file = tmp_path / "grid.png"
    image = Image.new("L", (400, 220), 255)
    draw = ImageDraw.Draw(image)
    for x in (30, 180, 330):
        draw.line((x, 25, x, 185), fill=0, width=2)
    for y in (25, 105, 185):
        draw.line((30, y, 330, y), fill=0, width=2)
    image.save(file)
    cap, text, desc = exchange(("capabilities", {}), ("read_text", {"source": str(file)}),
        ("describe_image", {"source": str(file), "modules": ["stats","ocr","tables"], "format": "json"}))
    assert "UNAVAILABLE" in row(cap, "ocr") and "could not run the Tesseract executable" in row(cap, "ocr")
    assert "OCR unavailable:" in text and "No text detected." not in text
    assert "2 rows x 2 cols" in text and "cells: text unavailable" in text
    modules = json.loads(desc)["modules"]
    assert modules["stats"]["available"] and not modules["ocr"]["available"]
    [table] = modules["tables"]["data"]["tables"]
    assert (table["rows"], table["cols"], table["cells"]) == (2, 2, None)
