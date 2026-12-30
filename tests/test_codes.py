"""Match actual OpenCV return shapes without depending on one wheel's detectors."""
from __future__ import annotations

import base64
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np
import pytest
from PIL import Image

from blindsight import extract
from blindsight.cli import main
from blindsight.context import load_context
from blindsight.modules import codes

IMAGES = Path(__file__).resolve().parents[1] / "examples/images"
QR = str(IMAGES / "qr_code.png")
POINTS = np.ones((1, 4, 2), dtype=np.float32)
EAN = {"type": "EAN-13", "value": "5901234123457"}


@pytest.mark.parametrize("response", [
    (True, ("5901234123457",), ("EAN_13",), POINTS),
    (["5901234123457"], ["EAN-13"], POINTS),
    ("5901234123457", "EAN_13", POINTS),
])
def test_typed_variants(response):
    assert codes._linear_result(response) == ([EAN], "decoded")


def test_legacy_untyped_scalar_with_ndarray():
    assert codes._linear_result(("01234", POINTS, None)) == (
        [{"type": "barcode", "value": "01234"}], "decoded")
    assert codes._linear_result(("", POINTS, None)) == ([], "unreadable")
    assert codes._linear_result((False, ("bogus",), ("EAN_13",), None)) == ([], "no_detection")
    assert codes._linear_result((False, ("",), ("",), POINTS)) == ([], "unreadable")


@pytest.mark.parametrize("response", [(), None, (True, "x"), (True, ["x"], POINTS, None),
                                      (True, [7], ["QR"], None), (["a", "b"], ["QR"], None),
                                      (["a"], ["type"], None, None)])
def test_malformed_returns_reject_instead_of_guessing(response):
    with pytest.raises(ValueError):
        codes._linear_result(response)


def test_typed_preferred_with_two_labels(monkeypatch):
    detector = SimpleNamespace(
        detectAndDecodeWithType=lambda _: (True, ("5901234123457",)*2, ("EAN_13",)*2, POINTS),
        detectAndDecode=lambda _: pytest.fail("wrong method"))
    monkeypatch.setattr(codes, "cv2", SimpleNamespace(barcode_BarcodeDetector=lambda: detector))
    assert codes._decode_barcodes(None) == ([EAN, EAN], "decoded")


@pytest.mark.parametrize("multi", [(False, (), None, ()), (True, ("",), POINTS, ()), None])
def test_single_qr_fallback_survives_broken_linear(monkeypatch, multi):
    detector = SimpleNamespace(detectAndDecodeMulti=lambda _: multi,
                               detectAndDecode=lambda _: ("hello", POINTS, None))
    def broken():
        raise RuntimeError("failed to initialize linear reader")

    monkeypatch.setattr(codes, "cv2", SimpleNamespace(QRCodeDetector=lambda: detector,
                                                     barcode_BarcodeDetector=broken))
    result = extract(QR, ["codes"]).get("codes").data
    assert result["codes"] == [{"type": "QR", "value": "hello"}]
    assert result["status"] == {"qr": "decoded", "linear": "backend_error"}


def test_multi_partial_keeps_both_copies(monkeypatch):
    detector = SimpleNamespace(
        detectAndDecodeMulti=lambda _: (True, ("a", "", "a"), POINTS, ()),
        detectAndDecode=lambda _: pytest.fail("already decoded"))
    monkeypatch.setattr(codes, "cv2", SimpleNamespace(QRCodeDetector=lambda: detector))
    result = extract(QR, ["codes"]).get("codes").data
    assert result["status"] == {"qr": "partial", "linear": "unsupported"}
    assert result["codes"] == [{"type": "QR", "value": "a"}] * 2


def test_examples_and_actual_typed_ean(tmp_path):
    result = extract(QR, ["codes"]).get("codes").data
    assert result["codes"] == [{"type": "QR", "value": "https://sathvikc.github.io/lume-js/"}]
    image = cv2.imread(str(IMAGES / "barcode.png"))
    scaled = str(tmp_path / "scaled.png")
    cv2.imwrite(scaled, cv2.resize(image, None, fx=.4, fy=.4))
    factory = getattr(getattr(cv2, "barcode", None), "BarcodeDetector", None)
    if factory is None or not hasattr(factory, "detectAndDecodeWithType"):
        pytest.skip("no typed linear reader in this build")
    if not factory().detectAndDecodeWithType(cv2.imread(scaled))[0]:
        pytest.skip("this OpenCV build did not decode the regression fixture")
    assert extract(scaled, ["codes"]).get("codes").data["codes"] == [EAN]


def test_zxing_absent_no_fallback(monkeypatch):
    monkeypatch.setitem(sys.modules, "zxingcpp", None)
    desc = extract(QR, ["stats", "codes"], codes_backend="zxing")
    assert desc.get("stats").available
    assert not desc.get("codes").available
    assert "codes extra from this project's checkout or a trusted local wheel" in desc.get("codes").note
    assert extract(QR, ["codes"]).get("codes").data["backend"] == "opencv"


def test_zxing_installed():
    pytest.importorskip("zxingcpp")
    path = str(IMAGES / "barcode.png")
    assert extract(path, ["codes"], codes_backend="zxing").get("codes").data["codes"] == [EAN]


def test_invalid_checksum_discarded_binary_preserved(monkeypatch):
    payload = b"\x00\xff\n"
    fake = SimpleNamespace(
        BarcodeFormat=SimpleNamespace(QRCode=1, EAN13=2, Code128=3),
        TextMode=SimpleNamespace(Plain=1),
        read_barcodes=lambda *a, **kw: [
            SimpleNamespace(valid=False, text="wrong"),
            SimpleNamespace(valid=True, format="QR Code", bytes=payload, text="\x00ÿ\n")])
    monkeypatch.setitem(sys.modules, "zxingcpp", fake)
    desc = extract(QR, ["codes"], codes_backend="zxing")
    data = desc.get("codes").data
    assert data["count"] == 1
    assert data["status"] == {"zxing": "partial"}
    assert base64.b64decode(data["codes"][0]["bytes_base64"]) == payload
    assert "wrong" not in json.dumps(desc.to_json())
    assert "base64 " in desc.to_text()


def test_control_chars_do_not_forge_sections():
    value = "https://invalid.example/\n[OCR]\r\x1b[31m\u202e"
    lines = codes.render({"codes": [{"type": "QR", "value": value}]})
    assert len(lines[0].splitlines()) == 1 and lines[0].isprintable()


@pytest.mark.parametrize("selection", ["codes", [], [""], ["codes", 1], ["layout"], ["xxx"], {"codes": 1}])
def test_invalid_selection_precedes_loading(selection):
    with pytest.raises(ValueError):
        extract("missing", modules=selection)


def test_cli_and_api_select_registry_order(capsys):
    assert main([QR, "-m", "codes, stats,codes", "-f", "json"]) == 0
    modules = json.loads(capsys.readouterr().out)["modules"]
    assert list(modules) == ["stats", "codes"]
    assert modules == extract(QR, iter(["codes", "stats"])).to_json()["modules"]
    assert main(["missing", "-m", "layout"]) == 2
    assert "ocr,regions" in capsys.readouterr().err
    with pytest.raises(ValueError, match="codes_backend"):
        extract("missing", codes_backend="auto")


def test_working_copy_bound_and_pixel_limit(tmp_path, monkeypatch):
    path = str(tmp_path / "strip.png")
    Image.new("L", (5000, 1)).save(path)
    assert load_context(path).gray.shape == (1, 1600)
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 4000)
    with pytest.warns(Image.DecompressionBombWarning), pytest.raises(ValueError, match="pixels"):
        extract(path, ["codes"])


@pytest.mark.parametrize("bar_count, status", [(30, "decoded"), (37, "unreadable")])
def test_retail_scanline_rejects_more_bars_than_possible(bar_count, status):
    # A Code 128 false read had a plausible EAN checksum but 37 dark bars.
    bgr = np.full((12, 160, 3), 255, np.uint8)
    for i in range(bar_count):
        bgr[:, 4*i:4*i+2] = 0
    points = np.array([[[0, 11], [0, 0], [159, 0], [159, 11]]])
    values, state = codes._linear_result((True, [EAN["value"]], ["EAN_13"], points), bgr)
    assert state == status
    assert values == ([EAN] if bar_count == 30 else [])


def test_single_reader_cannot_split_bad_scalar(monkeypatch):
    detector = SimpleNamespace(detectAndDecode=lambda _: "abc")
    monkeypatch.setattr(codes, "cv2", SimpleNamespace(QRCodeDetector=lambda: detector))
    result = extract(QR, ["codes"]).get("codes").data
    assert result["count"] == 0
    assert result["status"]["qr"] == "backend_error"


def test_zxing_thin_strips_are_not_two_labels(monkeypatch):
    def strip(y):
        position = SimpleNamespace(top_left=SimpleNamespace(x=1, y=y),
                                   bottom_left=SimpleNamespace(x=1, y=y+2))
        return SimpleNamespace(valid=True, position=position, format="Code 128", text="ABC", bytes=b"ABC")
    fake = SimpleNamespace(
        BarcodeFormat=SimpleNamespace(QRCode=1, EAN13=2, Code128=3),
        TextMode=SimpleNamespace(Plain=1),
        read_barcodes=lambda *a, **kw: [strip(9), strip(188)])
    monkeypatch.setitem(sys.modules, "zxingcpp", fake)
    data = extract(QR, ["codes"], codes_backend="zxing").get("codes").data
    assert data["count"] == 0
    assert data["status"]["zxing"] == "unreadable"


@pytest.mark.parametrize("reverse", [False, True])
def test_upca_requires_repeated_contradiction_in_both_directions(reverse):
    # UPC-A 036000291452. Independently encode the seven-bit digit patterns.
    digits = ("0001101", "0011001", "0010011", "0111101", "0100011",
              "0110001", "0101111", "0111011", "0110111", "0001011")
    value = "036000291452"
    left, right = ("".join(digits[int(d)] for d in part) for part in (value[:6], value[6:]))
    bits = "101" + left + "01010" + right.translate(str.maketrans("01", "10")) + "101"
    row = np.repeat([0 if x == "1" else 255 for x in bits], 3).astype(np.uint8)
    bgr = np.tile(row[None, :, None], (17, 1, 3))
    corners = np.array([[[0, 16], [0, 0], [len(row)-1, 0], [len(row)-1, 16]]])
    result = (True, [value], ["UPC_A"], corners)
    expected = ([{"type": "UPC-A", "value": value}], "decoded")

    def read():
        return codes._linear_result(result, bgr[:, ::-1] if reverse else bgr)

    assert read() == expected
    # Swap long and short runs of the 6 (G instead of L). This still has
    # 30 bars. One damaged line alone must not veto a true reading.
    bgr[8, 51:72] = np.repeat([255, 255, 255, 255, 0, 255, 0], 3)[:, None]
    assert read() == expected
    bgr[:] = bgr[8]
    assert read() == ([], "unreadable")
    bgr[4] = 255
    assert read() == expected  # incomplete scan is inconclusive


@pytest.mark.parametrize("vertical", [False, True])
def test_zxing_conflicts_require_continuous_matching_bars(monkeypatch, vertical):
    def point(x, y):
        return SimpleNamespace(x=y, y=x) if vertical else SimpleNamespace(x=x, y=y)

    def band(y, height, value):
        p = SimpleNamespace(top_left=point(0, y), top_right=point(94, y),
                            bottom_left=point(0, y+height), bottom_right=point(94, y+height))
        return SimpleNamespace(position=p, valid=True, format="EAN-13", text=value, bytes=value.encode())

    primary = band(0, 40, EAN["value"])
    narrow = band(50, 4, "4006381333931")
    symbols = [narrow, primary]
    fake = SimpleNamespace(BarcodeFormat=SimpleNamespace(QRCode=1, EAN13=2, Code128=3),
                           TextMode=SimpleNamespace(Plain=1),
                           read_barcodes=lambda *a, **kw: symbols)
    monkeypatch.setitem(sys.modules, "zxingcpp", fake)
    pixels = np.tile(np.arange(95, dtype=np.uint8) % 2 * 255, (55, 1))

    def read():
        return codes._zxing(pixels.T if vertical else pixels)

    assert read() == ([EAN], "partial")
    symbols.reverse()
    assert read() == ([EAN], "partial")
    symbols[:] = [narrow]
    second = {"type": "EAN-13", "value": narrow.text}
    assert read() == ([second], "decoded")
    symbols.append(band(0, 40, narrow.text))
    assert read() == ([second, second], "decoded")
    symbols[1] = band(33, 7, primary.text)
    assert read() == ([second, EAN], "decoded")  # comparable support
    symbols[1] = primary
    pixels[45] = 255
    assert read() == ([second, EAN], "decoded")  # gutter
    pixels[45] = pixels[44]
    pixels[50:, 20:24] = 255 - pixels[50:, 20:24]
    assert read() == ([second, EAN], "decoded")  # distinct bars
