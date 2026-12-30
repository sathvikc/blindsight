"""Local code readers. Never follow a value or infer it from printed text.

One reader per request. OpenCV's QR and linear detectors are independent,
and a failed detector must not erase the other detector's successes.
"""

from __future__ import annotations

import base64
import json
from typing import Any

import numpy as np

from ..context import ImageContext, ModuleUnavailable

NAME = "codes"
TITLE = "Codes"
BACKENDS = ("opencv", "zxing")
INSTALL_EXTRA = "codes extra from this project's checkout or a trusted local wheel"

try:
    import cv2
except ImportError:  # pragma: no cover
    cv2 = None

_TYPES = {"EAN_13": "EAN-13", "EAN_8": "EAN-8", "UPC_A": "UPC-A", "UPC_E": "UPC-E",
          "QR Code": "QR", "Code128": "Code 128"}
# A span of two pixels covers only three scanlines, as in the duplicate
# detections along the top and bottom edges of a blurred Code 128.
_MAX_REJECTED_SPAN = 2

# UPC-A digits have four alternating runs totalling seven modules. The
# colours invert on the right half, but the run lengths stay the same.
_UPC_RUNS = np.array([
    [3, 2, 1, 1], [2, 2, 2, 1], [2, 1, 2, 2], [1, 4, 1, 1], [1, 1, 3, 2],
    [1, 2, 3, 1], [1, 1, 1, 4], [1, 3, 1, 2], [1, 2, 1, 3], [3, 1, 1, 2],
])
# Only veto a gross short/long reversal, well beyond rounding a module.
_UPC_RUN_TOLERANCE = 2
# Compare only nearby ZXing edges, and only suppress a much less supported
# reading. A narrow label by itself says nothing about correctness.
_MAX_BRIDGE = 32
_SPAN_RATIO = 4

Code = dict[str, str]
Reading = tuple[list[Code], str]


def _strings(items) -> list[str]:
    """A scalar payload is one symbol. Point arrays are never type names."""
    if isinstance(items, str):
        return [items]
    if isinstance(items, (tuple, list)) and all(isinstance(i, str) for i in items):
        return list(items)
    raise ValueError("invalid decoder strings")


def _detected(points) -> bool:
    # OpenCV uses None or an empty array for no candidates. Never bool(array).
    return points is not None and len(points) > 0


def _reading(found: list[Code], unreadable: bool) -> Reading:
    if found:
        return found, "partial" if unreadable else "decoded"
    return [], "unreadable" if unreadable else "no_detection"


def _decode_qr(bgr) -> Reading:
    factory = getattr(cv2, "QRCodeDetector", None)
    if factory is None:
        return [], "unsupported"
    detector = factory()
    multi = getattr(detector, "detectAndDecodeMulti", None)
    detected = failed = False
    if multi is not None:
        try:
            ok, values, points, *_ = multi(bgr)
            if not isinstance(ok, (bool, np.bool_)):
                raise ValueError("invalid QR success flag")
            detected = _detected(points)
            if ok:
                values = _strings(values)
                found = [{"type": "QR", "value": v} for v in values if v]
                if found:
                    return _reading(found, len(found) < len(values))
                detected = True
        except Exception:
            failed = True

    # An empty multi result can still hide a readable single QR.
    single = getattr(detector, "detectAndDecode", None)
    if single is not None:
        result = single(bgr)
        if not isinstance(result, (list, tuple)):
            raise ValueError("invalid single QR response")
        value, points, *_ = result
        if not isinstance(value, str):
            raise ValueError("invalid single QR payload")
        if value:
            return [{"type": "QR", "value": value}], "decoded"
        detected |= _detected(points)
    elif multi is None:
        return [], "unsupported"
    if failed:
        return [], "backend_error"
    return _reading([], detected)


def _scan_runs(bgr, left, right) -> np.ndarray:
    """Measure alternating dark/light widths, excluding the quiet zones."""
    length = int(np.linalg.norm(right - left))
    if length < 2 or length > sum(bgr.shape[:2]):
        return np.array([], dtype=int)
    x, y = np.linspace(left, right, length + 1).round().astype(int).T
    pixels = bgr[y.clip(0, bgr.shape[0]-1), x.clip(0, bgr.shape[1]-1)]
    gray = cv2.cvtColor(pixels[:, None, :], cv2.COLOR_BGR2GRAY)
    _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
    edges = np.flatnonzero(np.diff(binary.ravel() == 0, prepend=False, append=False))
    return np.diff(edges)


def _supports_retail(bgr, corners, kind: str, value: str) -> bool:
    """Reject contradictory evidence without guessing a replacement.

    Two bars per digit plus six guards reject a known Code 128 misread.
    Even 30 bars can hide an EAN misread as UPC-A. Veto that reading only
    if the same run contradicts it across three complete scans, in each
    possible orientation. Incomplete side scans cannot establish a veto.
    """
    bars = {"EAN-13": 30, "UPC-A": 30, "EAN-8": 22}
    if kind not in bars:
        return True
    # OpenCV order is bottom-left, top-left, top-right, bottom-right.
    sides = np.asarray(corners).reshape(2, 2, 2)
    centre = _scan_runs(bgr, *sides.mean(axis=1))
    if len(centre) != 2 * bars[kind] - 1:
        return False
    if kind != "UPC-A":
        return True
    if len(value) != 12 or not value.isascii() or not value.isdigit():
        return False
    expected = _UPC_RUNS[[int(d) for d in value]]
    forward = backward = np.ones_like(expected, dtype=bool)
    for fraction in (0.5, 0.25, 0.75):
        runs = centre if fraction == 0.5 else _scan_runs(
            bgr, *(sides[:, 0] * fraction + sides[:, 1] * (1 - fraction)))
        if len(runs) != len(centre):
            return True
        # Drop the three guard runs on each end and five in the middle.
        digits = np.concatenate((runs[3:27], runs[32:-3])).reshape(12, 4)
        widths = 7 * digits / digits.sum(axis=1, keepdims=True)
        forward = forward & (abs(widths - expected) > _UPC_RUN_TOLERANCE)
        backward = backward & (abs(widths[::-1, ::-1] - expected) > _UPC_RUN_TOLERANCE)
        if not (forward.any() and backward.any()):
            return True
    return False


def _linear_result(result, bgr=None) -> Reading:
    """Handle typed/legacy tuples and the newer single untyped string API.

    The latter returns (value, points, straight_code). Its string cannot
    establish symbology, even if the value looks exactly like an EAN.
    """
    if not isinstance(result, (tuple, list)):
        raise ValueError("invalid barcode response")
    if len(result) == 4:
        ok, values, types, points = result
        if not isinstance(ok, (bool, np.bool_)):
            raise ValueError("invalid barcode success flag")
        if not ok:
            return _reading([], _detected(points))
    elif len(result) == 3:
        values, types, points = result
        if isinstance(values, str) and (types is None or isinstance(types, np.ndarray)):
            points, types = types, None
    else:
        raise ValueError("invalid barcode return arity")

    values = _strings(values)
    kinds = [] if types is None else _strings(types)
    if kinds and len(kinds) != len(values):
        raise ValueError("unpaired values and types")
    found = []
    for i, value in enumerate(values):
        if value:
            kind = kinds[i] if kinds else ""
            kind = _TYPES.get(kind, kind or "barcode")
            if bgr is not None and _detected(points) and not _supports_retail(bgr, points[i], kind, value):
                continue
            found.append({"type": kind, "value": value})
    return _reading(found, len(found) < len(values) if found else _detected(points))


def _decode_barcodes(bgr) -> Reading:
    factory = getattr(getattr(cv2, "barcode", None), "BarcodeDetector", None)
    if factory is None:
        factory = getattr(cv2, "barcode_BarcodeDetector", None)
    if factory is None:
        return [], "unsupported"
    detector = factory()
    decode = getattr(detector, "detectAndDecodeWithType", None)
    if decode is None:
        decode = getattr(detector, "detectAndDecode", None)
    if decode is None:
        return [], "unsupported"
    return _linear_result(decode(bgr), bgr)


def _conflicting_bands(gray, symbols) -> set[int]:
    """Find weaker EAN readings on a continuous strip of the same bars.

    ZXing may report disjoint bands for one curved symbol. Compare adjacent
    aligned edges only. A blank gutter or a changed bar pattern breaks the
    match, even for a very short second label. Leave ties and copies alone.
    """
    edges = []
    for i, symbol in enumerate(symbols):
        if not symbol.valid or str(symbol.format) != "EAN-13":
            continue
        p = symbol.position
        span = np.hypot(p.top_left.x - p.bottom_left.x, p.top_left.y - p.bottom_left.y)
        if span <= _MAX_REJECTED_SPAN:
            continue
        for a, b in ((p.top_left, p.top_right), (p.bottom_left, p.bottom_right)):
            if a.y == b.y:
                edges.append(((False, min(a.x, b.x), max(a.x, b.x)), a.y, span, i))
            elif a.x == b.x:
                edges.append(((True, min(a.y, b.y), max(a.y, b.y)), a.x, span, i))

    edges.sort()
    rejected = set()
    for left, right in zip(edges, edges[1:]):
        key, y, span, i = left
        other, end, size, j = right
        if key != other or end - y > _MAX_BRIDGE or symbols[i].text == symbols[j].text:
            continue
        if max(span, size) < _SPAN_RATIO * min(span, size):
            continue
        vertical, start, stop = key
        view = gray.T if vertical else gray
        if not (0 <= start < stop < view.shape[1] and 0 <= y < end < view.shape[0]):
            continue
        block = view[y:end+1, start:stop+1].astype(np.int16)
        # Bound every pixel change by one scanline standard deviation.
        # Compare against the stronger edge, including all intervening rows.
        reference = block[0 if span > size else -1]
        if np.max(abs(block - reference)) < reference.std():
            rejected.add(j if span > size else i)
    return rejected


def _zxing(gray) -> Reading:
    # Only scan the tested families. Enabling unrelated readers can cause
    # spurious short linear results on ordinary texture.
    try:
        import zxingcpp as zx
    except ImportError as exc:
        raise ModuleUnavailable(f"ZXing unavailable. Install the {INSTALL_EXTRA}.") from exc

    formats = [zx.BarcodeFormat.QRCode, zx.BarcodeFormat.EAN13, zx.BarcodeFormat.Code128]
    symbols = zx.read_barcodes(gray, formats=formats, return_errors=True,
                               text_mode=zx.TextMode.Plain)
    found = []
    conflicts = _conflicting_bands(gray, symbols)
    for i, symbol in enumerate(symbols):
        if not symbol.valid or i in conflicts:
            continue  # even a failed checksum can come with plausible text
        kind = str(symbol.format)
        if kind in ("EAN-13", "Code 128"):
            a, b = symbol.position.top_left, symbol.position.bottom_left
            if (a.x - b.x)**2 + (a.y - b.y)**2 <= _MAX_REJECTED_SPAN**2:
                continue
        code = {"type": _TYPES.get(kind, kind), "value": symbol.text}
        # Binary data or an alternative character encoding may not round-trip.
        # Keep the original bytes without duplicating ordinary UTF-8 in JSON.
        if symbol.bytes != symbol.text.encode("utf-8"):
            code["bytes_base64"] = base64.b64encode(symbol.bytes).decode("ascii")
        found.append(code)
    return _reading(found, len(found) < len(symbols))


def run(ctx: ImageContext) -> dict[str, Any]:
    if ctx.codes_backend == "zxing":
        readers = {"zxing": _zxing}
        pixels = ctx.gray
    else:
        if cv2 is None:
            raise ModuleUnavailable("opencv-python is not installed")
        readers = {"qr": _decode_qr, "linear": _decode_barcodes}
        pixels = ctx.bgr.copy()

    codes = []
    status = {}
    for name, read in readers.items():
        try:
            found, status[name] = read(pixels)
            codes.extend(found)
        except ModuleUnavailable:
            raise
        except Exception:
            status[name] = "backend_error"
    # OpenCV can reorder multi results between calls. Do not collapse two
    # physical labels just because they share a value.
    codes.sort(key=lambda c: (c["type"], c["value"], c.get("bytes_base64", "")))
    return {"count": len(codes), "codes": codes, "backend": ctx.codes_backend,
            "status": status}


def render(data: dict[str, Any]) -> list[str]:
    lines = []
    for code in data["codes"]:
        # Keep untrusted newlines, terminal controls and bidi marks out of the
        # descriptor structure. JSON retains the actual string.
        value = code["value"]
        if not value.isprintable():
            value = json.dumps(value, ensure_ascii=True)
        if "bytes_base64" in code:
            value = "base64 " + code["bytes_base64"]
        lines.append(f"{code['type']}: {value}")
    for name, state in data.get("status", {}).items():
        if state not in ("no_detection", "decoded"):
            lines.append(f"{name}: {state}")
    return lines or ["none"]
