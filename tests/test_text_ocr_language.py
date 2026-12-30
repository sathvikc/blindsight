"""Explicit local Tesseract language selection is limited to known text."""
import base64
import inspect
import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

import jsonschema
import pytest
from PIL import Image

from blindsight import extract, locate_text, locate_text_batch, extractor
from blindsight.cli import main
from blindsight.mcp_schemas import OUTPUT_SCHEMAS
from blindsight import mcp_server
from blindsight.modules import ocr


@pytest.fixture
def controlled(tmp_path, monkeypatch):
    path = tmp_path / "words.png"
    Image.new("RGB", (400, 200), "white").save(path)
    calls = {"init": [], "ocr": []}
    def initialize(argv, **opts):
        calls["init"].append((argv, opts))
        return SimpleNamespace(returncode=0, stderr=b"")
    def read(image, **opts):
        calls["ocr"].append((image.size, opts))
        return {"text": ["తెలుగు", "Anchor"], "conf": [98, 96],
                "left": [10, 100], "top": [20, 20], "width": [60, 50], "height": [20, 20],
                "block_num": [1, 1], "par_num": [1, 1], "line_num": [1, 1]}
    fake = SimpleNamespace(pytesseract=SimpleNamespace(tesseract_cmd="/opt/engine with spaces/tesseract"),
                           TesseractNotFoundError=OSError, image_to_data=read)
    monkeypatch.setattr(ocr, "pytesseract", fake)
    monkeypatch.setattr(ocr, "Output", SimpleNamespace(DICT="dict"))
    monkeypatch.setattr(ocr.subprocess, "run", initialize)
    return path, calls


def test_explicit_language_normalization_order_and_default_unchanged(controlled):
    path, calls = controlled
    a = locate_text(path, "తెలుగు")
    assert "ocr_language" not in a and calls["init"] == []
    assert calls["ocr"] == [((400, 200), {"output_type": "dict", "timeout": 10})]
    calls["ocr"].clear()
    b = locate_text(path, "తెలుగు", ocr_language="eng+tel")
    assert b.pop("ocr_language") == "eng+tel" and a == b
    assert calls["init"] == [(["/opt/engine with spaces/tesseract", "--print-parameters", "-l", "eng+tel"],
                              {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL,
                               "stderr": subprocess.PIPE, "timeout": 5, "check": False})]
    assert calls["ocr"] == [((400, 200), {"output_type": "dict", "timeout": 10, "lang": "eng+tel"})]
    assert "ocr_language" not in inspect.signature(extract).parameters
    # An ordinary extraction, including mixed selection, must not trigger
    # explicit initialization or language forwarding after an earlier request.
    calls["init"].clear(); calls["ocr"].clear()
    assert extract(path, modules=["ocr", "stats"]).get("ocr").available
    assert calls["init"] == [] and "lang" not in calls["ocr"][0][1]


def test_explicit_batch_uses_one_preflight_all_normal_recovery_passes(controlled, monkeypatch):
    path, calls = controlled
    original = ocr.pytesseract.image_to_data
    def read(image, **opts):
        result = original(image, **opts)
        if len(calls["ocr"]) == 1:
            result["conf"] = [20, 20]
        return result
    monkeypatch.setattr(ocr.pytesseract, "image_to_data", read)
    monkeypatch.setattr(ocr, "_candidates", lambda gray: iter([
        ("binarized", Image.new("RGB", (800, 400)), lambda x, y: (x / 2, y / 2))]))
    q = ["తెలుగు", "Anchor", "తెలుగు", "absent"]
    b = locate_text_batch(path, q, ocr_language="tel+eng", crop=(0, 0, 1, 1))
    jsonschema.validate(b, OUTPUT_SCHEMAS["locate_text_batch"])
    assert len(calls["init"]) == 1 and calls["init"][0][0][-1] == "tel+eng"
    assert [c[1]["lang"] for c in calls["ocr"]] == ["tel+eng", "tel+eng"]
    assert [c[0] for c in calls["ocr"]] == [(400, 200), (800, 400)]
    assert all(r["ocr_language"] == "tel+eng" and "region" in r and r["ocr_pass"] == "binarized"
               for r in b["results"])
    assert [r["observed_match_count"] for r in b["results"]] == [1, 1, 1, 0]
    assert b["results"][0] == b["results"][2]
    b["results"][0]["matches"][0]["words"][0]["quad"][0][0] = -1
    assert b["results"][2]["matches"][0]["words"][0]["quad"][0][0] >= 0


@pytest.mark.parametrize("err", [
    SimpleNamespace(returncode=1, stderr=b""),
    SimpleNamespace(returncode=0, stderr=b"Failed loading /private/tessdata/foo.traineddata"),
    SimpleNamespace(returncode=0, stderr=b"benign-looking warning"),
    SimpleNamespace(returncode=0, stderr=b"\n"),
    subprocess.TimeoutExpired("tesseract", 5),
    FileNotFoundError("/private/binary"),
])
def test_unverified_explicit_initialization_is_unavailable_not_absent(controlled, monkeypatch, err):
    path, calls = controlled
    def initialize(*args, **kwargs):
        calls["init"].append((args, kwargs))
        if isinstance(err, Exception):
            raise err
        return err
    monkeypatch.setattr(ocr.subprocess, "run", initialize)
    result = locate_text_batch(path, ["తెలుగు", "absent"], ocr_language="eng+tel")
    jsonschema.validate(result, OUTPUT_SCHEMAS["locate_text_batch"])
    assert len(calls["init"]) == 1 and not calls["ocr"]
    for r in result["results"]:
        assert r["status"] == "ocr_unavailable" and "observed_match_count" not in r and r["matches"] == []
        assert r["ocr_language"] == "eng+tel" and "could not verify" in r["reason"]
        assert "language data" in r["reason"] and "/private/" not in json.dumps(r)


def test_missing_ocr_reader_retains_requested_provenance_without_preflight(controlled, monkeypatch):
    path, calls = controlled
    monkeypatch.setattr(ocr, "pytesseract", None)
    r = locate_text(path, "Anchor", ocr_language="spa")
    jsonschema.validate(r, OUTPUT_SCHEMAS["locate_text"])
    assert r["status"] == "ocr_unavailable" and r["ocr_language"] == "spa"
    assert "ocr extra from this project's checkout or a trusted local wheel" in r["reason"] and "observed_match_count" not in r
    assert not calls["init"] and not calls["ocr"]


@pytest.mark.parametrize("value", ["", "+eng", "eng+", "eng+eng", "eng+hin+tel", "ENG", "../spa",
                                   "script/Devanagari", "--flag", "eng spa", "eng\n", "eng\x00", "é",
                                   "osd", "eng+equ", "a"*33, 123, True, ["eng"]])
def test_bad_language_selection_before_source_io(value, monkeypatch, capsys):
    def bomb(*args, **kw):
        raise AssertionError("source or OCR initialized before language validation")
    monkeypatch.setattr(mcp_server, "_source_bytes", bomb)
    monkeypatch.setattr(extractor, "_load_ocr_context", bomb)
    monkeypatch.setattr(ocr.subprocess, "run", bomb)
    with pytest.raises(extractor.SelectionError, match="ocr_language"):
        locate_text("/not-read", "x", ocr_language=value)
    with pytest.raises(extractor.SelectionError, match="ocr_language"):
        locate_text_batch("/not-read", ["x"], ocr_language=value)
    for tool, query in (("locate_text", {"query": "x"}), ("locate_text_batch", {"queries": ["x"]})):
        r = mcp_server._handle_tools_call({"name": tool, "arguments": {
            **query, "source": "https://not-read.example", "ocr_language": value}})
        assert r["isError"] and "ocr_language" in r["content"][0]["text"]
    if isinstance(value, str):
        assert main(["/not-read", "--locate-text", "x", "--ocr-language="+value]) == 2
        assert "ocr_language" in capsys.readouterr().err


def test_language_not_accepted_on_other_tools_and_null(controlled, monkeypatch, capsys):
    path, calls = controlled
    monkeypatch.setattr(mcp_server, "_source_bytes", lambda *a: pytest.fail("source read"))
    for name in ("describe_image", "read_text", "inspect_region", "measure_color_palette", "capabilities"):
        r = mcp_server._handle_tools_call({"name": name, "arguments": {"source": str(path), "ocr_language": "eng"}})
        assert r["isError"] and "only by locate_text" in r["content"][0]["text"]
    for name, q in (("locate_text", {"query": "x"}), ("locate_text_batch", {"queries": ["x"]})):
        r = mcp_server._handle_tools_call({"name": name, "arguments": {**q, "source": str(path), "ocr_language": None}})
        assert r["isError"] and "language choice" in r["content"][0]["text"]
    assert main([str(path), "-m", "ocr", "--ocr-language", "eng"]) == 2
    assert "require --locate-text" in capsys.readouterr().err
    with pytest.raises(SystemExit):
        main([str(path), "--locate-text", "x", "--ocr-language", "eng", "--ocr-language", "tel"])
    assert "exactly one" in capsys.readouterr().err
    with pytest.raises(extractor.SelectionError, match="known-text"):
        extractor.extract_selected(path, [ocr, extractor.codes], "opencv", ocr_language="eng")
    assert not calls["init"] and not calls["ocr"]


def test_public_language_boundary_accepts_underscore_and_exact_max_length(controlled):
    path, calls = controlled
    assert locate_text(path, "Anchor", ocr_language="chi_sim")["ocr_language"] == "chi_sim"
    language = "a"*32 + "+" + "b"*32
    assert len(language) == 65 and locate_text(path, "Anchor", ocr_language=language)["ocr_language"] == language
    assert [x[0][-1] for x in calls["init"]] == ["chi_sim", language]


def test_cli_and_mcp_explicit_language_provenance_and_inline(controlled, capsys):
    path, calls = controlled
    expected = locate_text_batch(path, ["తెలుగు", "Anchor"], ocr_language="tel+eng")
    assert main([str(path), "--locate-texts", '["తెలుగు","Anchor"]', "--ocr-language", "tel+eng", "-f", "json"]) == 0
    assert json.loads(capsys.readouterr().out) == expected
    for strict in (False, True):
        params = {"name": "locate_text_batch", "arguments": {"source": str(path), "queries": ["తెలుగు", "Anchor"],
                                                              "ocr_language": "tel+eng", "format": "json"}}
        r = mcp_server._handle_tools_call(params, structured=True, json_only=strict)
        assert not r["isError"] and r["structuredContent"] == expected
        jsonschema.validate(r["structuredContent"], OUTPUT_SCHEMAS["locate_text_batch"])
    r = mcp_server._handle_tools_call(params, structured=False)
    assert json.loads(r["content"][0]["text"]) == expected
    inline = "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode()
    r = mcp_server._tool_locate_text({"source": inline, "query": "తెలుగు", "ocr_language": "tel+eng", "format": "json"}, native=True)
    assert r == {**expected["results"][0], "source": "<data URI>"}
    assert main([str(path), "--locate-text", "Anchor", "--ocr-language", "eng"]) == 0
    assert "requested OCR language: eng" in capsys.readouterr().out


def test_actual_english_explicit_matches_default_when_available(tmp_path):
    if ocr.pytesseract is None:
        pytest.skip("pytesseract not installed")
    try:
        if "eng" not in ocr.pytesseract.get_languages():
            pytest.skip("English Tesseract data not installed")
    except ocr.pytesseract.TesseractNotFoundError:
        pytest.skip("Tesseract binary not installed")
    path = Path(__file__).resolve().parents[1] / "examples/ocr-engine-order/staggered-columns.png"
    q = ["PART ONE", "Start here"]
    a = locate_text_batch(path, q)
    b = locate_text_batch(path, q, ocr_language="eng")
    assert all(r.pop("ocr_language") == "eng" for r in b["results"])
    assert a == b and all(r["observed_match_count"] == 1 for r in a["results"])
    for language in ("eng+clearly_missing", "clearly_missing+eng"):
        assert all(r["status"] == "ocr_unavailable" and "observed_match_count" not in r
                   for r in locate_text_batch(path, q, ocr_language=language)["results"])


def test_explicit_language_keeps_existing_source_views_and_crop(controlled):
    path, calls = controlled
    root = Path(__file__).resolve().parents[1] / "examples"
    plans = [
        (root / "display-coordinates" / "order-encoded.jpg", {"coordinate_frame": "display"}, "source_orientation"),
        (root / "animation-frames" / "status.gif", {"frame_index": 2}, "source_frame"),
        (root / "icc-color" / "swapped.png", {"color_mode": "icc-srgb"}, "color_view"),
    ]
    for p, opts, field in plans:
        a = locate_text_batch(p, ["Anchor", "absent"], crop=(0, 0, 1, 1), **opts)
        b = locate_text_batch(p, ["Anchor", "absent"], crop=(0, 0, 1, 1), ocr_language="eng", **opts)
        assert all(r.pop("ocr_language") == "eng" and field in r and "region" in r for r in b["results"])
        assert a == b
        assert calls["init"][-1][0][-1] == "eng"
    assert len(calls["init"]) == len(plans)


def test_actual_corrupt_pack_listed_but_explicit_mixed_refuses(tmp_path, monkeypatch):
    import re
    import shutil
    if ocr.pytesseract is None:
        pytest.skip("pytesseract not installed")
    try:
        listed = subprocess.run([ocr.pytesseract.pytesseract.tesseract_cmd, "--list-langs"],
                                capture_output=True, text=True, timeout=10, check=True)
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("system Tesseract not available")
    directory = re.search(r'List of available languages in "([^"]+)"', listed.stdout)
    if directory is None:
        pytest.skip("Tesseract does not list its language data directory")
    eng = Path(directory.group(1)) / "eng.traineddata"
    if not eng.is_file():
        pytest.skip("English data unavailable")
    packs = tmp_path / "language packs with spaces"
    packs.mkdir()
    shutil.copyfile(eng, packs / eng.name)
    (packs / "broken.traineddata").write_bytes(b"not a traineddata file")
    monkeypatch.setenv("TESSDATA_PREFIX", str(packs))
    assert "broken" in ocr.pytesseract.get_languages()
    path = tmp_path / "image.png"
    Image.new("RGB", (300, 100), "white").save(path)
    def not_read(*args, **opts):
        pytest.fail("OCR attempted after failed language initialization")
    monkeypatch.setattr(ocr.pytesseract, "image_to_data", not_read)
    for language in ("broken", "eng+broken", "broken+eng", "eng+notthere", "notthere+eng"):
        r = locate_text(path, "Anchor", ocr_language=language)
        assert r["ocr_language"] == language and r["status"] == "ocr_unavailable"
        assert "could not verify" in r["reason"] and str(packs) not in r["reason"]
        assert "observed_match_count" not in r
