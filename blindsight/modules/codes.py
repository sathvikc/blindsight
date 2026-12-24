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

try:
    import cv2
except ImportError:  # pragma: no cover
    cv2 = None

_TYPES = {"EAN_13": "EAN-13", "EAN_8": "EAN-8", "UPC_A": "UPC-A", "UPC_E": "UPC-E",
          "QR Code": "QR", "Code128": "Code 128"}
# A span of two pixels covers only three scanlines, as in the duplicate
# detections along the top and bottom edges of a blurred Code 128.
_MAX_REJECTED_SPAN = 2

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


def _supports_retail(bgr, corners, kind: str) -> bool:
    """Reject a possible Code 128 misread even if the EAN checksum passes.

    Each EAN digit group contributes two dark bars. The start, middle
    and end guards add six more. Check the centre scanline across the
    reported quadrilateral. Damage or background clutter can lose a real
    read here, preferable to asserting a contradictory value.
    """
    bars = {"EAN-13": 30, "UPC-A": 30, "EAN-8": 22}
    if kind not in bars:
        return True
    # OpenCV order is bottom-left, top-left, top-right, bottom-right.
    left, right = np.asarray(corners).reshape(2, 2, 2).mean(axis=1)
    length = int(np.linalg.norm(right - left))
    if length < 2 or length > sum(bgr.shape[:2]):
        return False
    x, y = np.linspace(left, right, length + 1).round().astype(int).T
    pixels = bgr[y.clip(0, bgr.shape[0]-1), x.clip(0, bgr.shape[1]-1)]
    gray = cv2.cvtColor(pixels[:, None, :], cv2.COLOR_BGR2GRAY)
    _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
    starts = np.diff((binary.ravel() == 0).astype(int), prepend=0) == 1
    return np.count_nonzero(starts) == bars[kind]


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
            if bgr is not None and _detected(points) and not _supports_retail(bgr, points[i], kind):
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


def _zxing(gray) -> Reading:
    # Only scan the tested families. Enabling unrelated readers can cause
    # spurious short linear results on ordinary texture.
    try:
        import zxingcpp as zx
    except ImportError as exc:
        raise ModuleUnavailable("ZXing unavailable. Install blindsight[codes]") from exc

    formats = [zx.BarcodeFormat.QRCode, zx.BarcodeFormat.EAN13, zx.BarcodeFormat.Code128]
    symbols = zx.read_barcodes(gray, formats=formats, return_errors=True,
                               text_mode=zx.TextMode.Plain)
    found = []
    for symbol in symbols:
        if not symbol.valid:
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
