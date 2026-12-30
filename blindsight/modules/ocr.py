"""Text extraction (OCR) via Tesseract.

Optional module. It degrades gracefully to "unavailable" when either the ``pytesseract`` Python package or the system ``tesseract`` binary is missing, so the rest of the descriptor is unaffected. Word-level confidences are aggregated into a single reliability hint, and the dominant text block's position and relative size are reported.

Words are reassembled from Tesseract's block/paragraph/line indices. The default prioritizes block top-left position and keeps each block together; separate blocks in a column can interleave. Explicit engine order instead preserves the winning Tesseract sequence, without verifying human reading order.

Hard images get extra candidate passes, each targeting a specific classical failure mode:

- **binarized** — upscale + Otsu threshold, for small or faint text; - **inverted** — for light text on a dark background (slides, terminals), attempted only when the image is actually dark; - **deskewed** — for tilted scans and photographed documents, attempted only when the ink's minimum-area rectangle shows a measurable, plausible tilt.

A candidate replaces the first pass only if it scores strictly higher on total confidence mass. When the first pass found *nothing*, a candidate is accepted only with strong evidence (several words at solid confidence), so honest negatives — a photo with no text — are less likely to produce false text in the extra passes.
"""

from __future__ import annotations

import json
import math
import subprocess
from functools import partial
from itertools import groupby
from typing import Any, Callable, Iterator

import cv2
import numpy as np
from PIL import Image

from ..context import ImageContext, ModuleUnavailable, _OCRContext
from ..geometry import region_name

NAME = "ocr"
TITLE = "OCR"
INSTALL_EXTRA = "ocr extra from this project's checkout or a trusted local wheel"
ORDER_NOTICE = "reading order: Tesseract engine sequence (not verified human order)"

_LOW_CONF = 75.0   # below this mean confidence, candidate passes are attempted
_UPSCALE = 2.0     # magnification for the binarized/inverted passes

# Light-on-dark text implies a dark image; the inverted pass is only attempted
# below this mean luminance so bright, text-free photos never get an extra
# chance to hallucinate.
_DARK_MEAN = 110.0

# Deskew bounds: below the minimum Tesseract copes natively and rotation would
# only blur the glyphs; above the maximum the minAreaRect estimate itself is
# the likely error, so we refuse to guess.
_DESKEW_MIN_DEG = 2.0
_DESKEW_MAX_DEG = 30.0
_MIN_INK_PIXELS = 200  # fewer ink pixels than this cannot support a skew estimate

# Rescue bar: a candidate pass starting from zero first-pass words must clear
# this to be believed. Tesseract on textureless noise produces scattered
# low-confidence fragments; genuine recovered text produces several words at
# solid confidence. This is what keeps "no text" answers honest.
_RESCUE_MIN_WORDS = 2
_RESCUE_MIN_CONF = 60.0

try:
    import pytesseract
    from pytesseract import Output
except ImportError:  # pragma: no cover
    pytesseract = None
    Output = None

# Maps a candidate-pass point back into original image coordinates.
PointMapper = Callable[[float, float], tuple[float, float]]


def _size_label(height: float, image_height: int) -> str:
    frac = height / max(image_height, 1)
    if frac < 0.03:
        return "small"
    if frac < 0.08:
        return "medium"
    return "large"


_LANGUAGE_INIT_UNVERIFIED = "requested OCR language initialization could not be verified"


def _verify_language(language: str) -> None:
    # Tesseract can exit successfully with only some requested languages.
    # Initialize the exact ordered choice before any reader pass, without
    # sending an image. A success warning is not verified initialization.
    try:
        result = subprocess.run(
            [pytesseract.pytesseract.tesseract_cmd, "--print-parameters", "-l", language],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=5, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        raise ModuleUnavailable(_LANGUAGE_INIT_UNVERIFIED) from None
    if result.returncode or result.stderr:
        raise ModuleUnavailable(_LANGUAGE_INIT_UNVERIFIED)


def _extract_words(pil: Image.Image, *, language: str | None = None) -> list[dict[str, Any]]:
    """Run Tesseract on one image and return kept word records."""
    options = {} if language is None else {"lang": language}
    data = pytesseract.image_to_data(pil, output_type=Output.DICT, timeout=10, **options)
    words: list[dict[str, Any]] = []
    for i, text in enumerate(data["text"]):
        text = text.strip()
        conf = float(data["conf"][i])
        if not text or conf < 0:
            continue
        words.append({
            "text": text,
            "conf": conf,
            "left": int(data["left"][i]),
            "top": int(data["top"][i]),
            "width": int(data["width"][i]),
            "height": int(data["height"][i]),
            "line": (int(data["block_num"][i]),
                     int(data["par_num"][i]),
                     int(data["line_num"][i])),
        })
    return words


def _order_lines(words: list[dict[str, Any]], *, order: str = "spatial") -> list[dict[str, Any]]:
    """Reassemble words into reading-ordered lines.

    Words are grouped by their (block, paragraph, line) key and ordered left to right within a line. Lines are then ordered block-first: blocks sort by their top-left corner, and lines sort spatially *within* their block. This keeps each individual block contiguous, but separate blocks across columns may interleave, especially if they start at different heights.

    Each record carries a ``para`` key (block, paragraph) so callers can recover paragraph structure from the flat line list.
    Engine order is an explicit alternative: preserve the native winning pass sequence without spatial reordering or human-order inference.
    """
    if order == "engine":
        # Preserve contiguous native line runs and word order exactly. Do
        # not sort by position or merge a repeated noncontiguous line key.
        runs = ((key, list(group)) for key, group in groupby(words, key=lambda w: w["line"]))
    elif order == "spatial":
        grouped: dict[tuple[int, int, int], list[dict[str, Any]]] = {}
        for w in words:
            grouped.setdefault(w["line"], []).append(w)
        runs = grouped.items()
    else:
        raise ValueError("ocr_order must be spatial or engine")

    records: list[dict[str, Any]] = []
    for key, ws in runs:
        if order == "spatial":
            ws.sort(key=lambda w: w["left"])
        records.append({
            "text": " ".join(w["text"] for w in ws),
            "left": min(w["left"] for w in ws),
            "top": min(w["top"] for w in ws),
            "right": max(w["left"] + w["width"] for w in ws),
            "bottom": max(w["top"] + w["height"] for w in ws),
            "para": key[:2],
        })

    if order == "engine":
        return records

    block_bbox: dict[int, tuple[int, int]] = {}
    for r in records:
        block = r["para"][0]
        top, left = block_bbox.get(block, (r["top"], r["left"]))
        block_bbox[block] = (min(top, r["top"]), min(left, r["left"]))

    records.sort(key=lambda r: (*block_bbox[r["para"][0]], r["top"], r["left"]))
    return records


def _paragraphs(line_records: list[dict[str, Any]]) -> list[list[str]]:
    """Group ordered line texts into their Tesseract paragraphs."""
    paras: list[list[str]] = []
    current_key: tuple[int, int] | None = None
    for r in line_records:
        if r["para"] != current_key:
            paras.append([])
            current_key = r["para"]
        paras[-1].append(r["text"])
    return paras


def _engine_order_evidence(records: list[dict[str, Any]]) -> dict[str, Any]:
    """The engine's contiguous block/paragraph runs, not inferred articles."""
    blocks = []
    for block_id, group in groupby(enumerate(records), key=lambda item: item[1]["para"][0]):
        items = list(group)
        paragraphs = []
        for para_id, part in groupby(items, key=lambda item: item[1]["para"][1]):
            positions = list(part)
            paragraphs.append({"paragraph_id": para_id,
                               "line_range": [positions[0][0], positions[-1][0] + 1]})
        blocks.append({"block_id": block_id,
                       "line_range": [items[0][0], items[-1][0] + 1],
                       "paragraphs": paragraphs})
    return {"mode": "engine", "human_order_verified": False, "blocks": blocks}


def _to_gray(pil: Image.Image) -> np.ndarray:
    return cv2.cvtColor(np.asarray(pil.convert("RGB")), cv2.COLOR_RGB2GRAY)


def _map_words(words: list[dict[str, Any]],
               mapper: PointMapper, *, extent_limit: int = 0) -> list[dict[str, Any]]:
    """Rewrite word boxes from candidate-pass space into original space.

    All four corners are mapped and re-boxed, which stays exact for scaling and gives the axis-aligned hull under rotation — close enough at the small angles the deskew pass permits for layout linking to keep working.
    """
    mapped: list[dict[str, Any]] = []
    for i, w in enumerate(words):
        corners = [
            mapper(w["left"], w["top"]),
            mapper(w["left"] + w["width"], w["top"]),
            mapper(w["left"], w["top"] + w["height"]),
            mapper(w["left"] + w["width"], w["top"] + w["height"]),
        ]
        xs = [c[0] for c in corners]
        ys = [c[1] for c in corners]
        mapped.append({**w,
                       **({"_extent_quad": [corners[i] for i in (0, 1, 3, 2)]
                           if w["width"] > 0 and w["height"] > 0 else None} if i < extent_limit else {}),
                       "left": int(min(xs)), "top": int(min(ys)),
                       "width": int(max(xs) - min(xs)),
                       "height": int(max(ys) - min(ys))})
    return mapped


def _binarized_pass(gray: np.ndarray,
                    invert: bool) -> tuple[Image.Image, PointMapper]:
    """Upscale + Otsu-threshold, optionally inverting light-on-dark text."""
    src = 255 - gray if invert else gray
    up = cv2.resize(src, None, fx=_UPSCALE, fy=_UPSCALE,
                    interpolation=cv2.INTER_CUBIC)
    _t, binar = cv2.threshold(up, 0, 255,
                              cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return Image.fromarray(binar), lambda x, y: (x / _UPSCALE, y / _UPSCALE)


def _estimate_skew(gray: np.ndarray) -> float | None:
    """Estimate page tilt from the ink pixels' minimum-area rectangle.

    Ink is the minority side of an Otsu split (text covers less area than its page). The rectangle's angle is normalised into (-45°, 45°] — covering both OpenCV angle conventions — and returned as the correction to feed to ``cv2.getRotationMatrix2D``. ``None`` means "no measurable, trustworthy tilt": too little ink, too small an angle, or one too large to believe.
    """
    _t, bw = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    white = cv2.countNonZero(bw)
    ink_count = min(white, bw.size - white)
    if ink_count < _MIN_INK_PIXELS:
        return None
    # On an exact tie, dark ink wins as before. bw is private to this pass.
    if white * 2 >= bw.size:
        cv2.bitwise_not(bw, dst=bw)

    # minAreaRect works on the convex hull. Every ink pixel between the
    # leftmost and rightmost in a row lies on their segment, so only those
    # endpoints can affect the hull. Preserve row-major order for ties.
    h, w = bw.shape
    if ink_count <= 2 * h:
        # Sparse or extremely tall images may have fewer pixels than endpoints
        # to allocate. Collect those points directly.
        pts = cv2.findNonZero(bw).reshape(-1, 2).astype(np.float32)
    else:
        left = bw.argmax(axis=1)
        right = w - 1 - cv2.flip(bw, 1).argmax(axis=1)
        present = bw[np.arange(h), left] != 0
        # Exclude empty rows and count singleton rows just once.
        ys, side = np.nonzero(np.column_stack((present, present & (right != left))))
        xs = np.where(side, right[ys], left[ys])
        pts = np.column_stack((xs, ys)).astype(np.float32)
    angle = float(cv2.minAreaRect(pts)[-1])
    if angle > 45:
        angle -= 90
    elif angle < -45:
        angle += 90
    if not (_DESKEW_MIN_DEG <= abs(angle) <= _DESKEW_MAX_DEG):
        return None
    return angle


def _deskew_pass(gray: np.ndarray,
                 angle: float) -> tuple[Image.Image, PointMapper]:
    """Rotate the page level, expanding the canvas so no text is cropped."""
    h, w = gray.shape
    matrix = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
    cos, sin = abs(matrix[0, 0]), abs(matrix[0, 1])
    new_w = int(h * sin + w * cos)
    new_h = int(h * cos + w * sin)
    matrix[0, 2] += new_w / 2 - w / 2
    matrix[1, 2] += new_h / 2 - h / 2
    # Fill the exposed corners with the median luminance (≈ page background)
    # so they don't read as huge dark shapes.
    bg = int(np.median(gray))
    rotated = cv2.warpAffine(gray, matrix, (new_w, new_h),
                             flags=cv2.INTER_CUBIC, borderValue=bg)
    inverse = cv2.invertAffineTransform(matrix)

    def mapper(x: float, y: float) -> tuple[float, float]:
        return (inverse[0, 0] * x + inverse[0, 1] * y + inverse[0, 2],
                inverse[1, 0] * x + inverse[1, 1] * y + inverse[1, 2])

    return Image.fromarray(rotated), mapper


def _candidates(gray: np.ndarray) -> Iterator[tuple[str, Image.Image, PointMapper]]:
    """Yield the candidate passes applicable to this image, cheapest first."""
    yield ("binarized", *_binarized_pass(gray, invert=False))
    if float(gray.mean()) < _DARK_MEAN:
        yield ("inverted", *_binarized_pass(gray, invert=True))
    angle = _estimate_skew(gray)
    if angle is not None:
        yield ("deskewed", *_deskew_pass(gray, angle))


def _conf_mass(words: list[dict[str, Any]]) -> float:
    return sum(w["conf"] for w in words)


def _beats(current: list[dict[str, Any]],
           candidate: list[dict[str, Any]]) -> bool:
    """Decide whether a candidate pass replaces the current best.

    Against existing words the bar is simply more total confidence. Against *no* words it is the rescue bar: enough words at solid confidence that the result is believable as real recovered text rather than noise.
    """
    if not candidate:
        return False
    if current:
        return _conf_mass(candidate) > _conf_mass(current)
    return (len(candidate) >= _RESCUE_MIN_WORDS
            and _conf_mass(candidate) / len(candidate) >= _RESCUE_MIN_CONF)


def _numeric_conflicts(first: list[dict[str, Any]],
                       later: list[dict[str, Any]]) -> list[dict[str, str]]:
    """Flag competing digit readings at substantially overlapping word boxes.

    This is disagreement evidence, not proof either reading is correct.
    Restrict the comparison to digit-bearing words with overlapping geometry;
    it cannot discover every segmentation or recognition error.
    """
    conflicts: list[dict[str, str]] = []
    for a in first[:500]:
        if not any(ch.isdigit() for ch in a["text"]):
            continue
        for b in later[:500]:
            if a["text"] == b["text"] or not any(ch.isdigit() for ch in b["text"]):
                continue
            ax, ay, aw, ah = (a[k] for k in ("left", "top", "width", "height"))
            bx, by, bw, bh = (b[k] for k in ("left", "top", "width", "height"))
            overlap = max(0, min(ax+aw,bx+bw)-max(ax,bx))*max(0,min(ay+ah,by+bh)-max(ay,by))
            union = aw*ah+bw*bh-overlap
            if union > 0 and overlap/union >= 0.5:
                conflict = {"original": a["text"], "alternative": b["text"]}
                if conflict not in conflicts:
                    conflicts.append(conflict)
                if len(conflicts) >= 20:
                    return conflicts
    return conflicts


def _word_extent(word: dict[str, Any], width: int, height: int) -> dict[str, Any]:
    """Expose the engine rectangle, before integer re-boxing of transformed words."""
    l, t, w, h = (word[k] for k in ("left", "top", "width", "height"))
    corners = word.get("_extent_quad", [(l, t), (l+w, t), (l+w, t+h), (l, t+h)]
                       if w > 0 and h > 0 else None)
    quad = None
    bbox = None
    if corners is not None and all(math.isfinite(v) for pair in corners for v in pair):
        quad = [[float(x / width), float(y / height)] for x, y in corners]
        bbox = [min(p[0] for p in quad), min(p[1] for p in quad),
                max(p[0] for p in quad), max(p[1] for p in quad)]
    return {"text": word["text"],
            "confidence": word["conf"] if math.isfinite(word["conf"]) else None,
            "quad": quad, "bbox": bbox,
            "within_image": bbox is not None and all(0 <= value <= 1 for value in bbox)}


def run(ctx: ImageContext | _OCRContext) -> dict[str, Any]:
    ctx.ocr_spatial_line_boxes = None
    if pytesseract is None:
        raise ModuleUnavailable("pytesseract is not installed (pip install pytesseract)")

    read_words = _extract_words
    if isinstance(ctx, _OCRContext) and ctx.ocr_language is not None:
        _verify_language(ctx.ocr_language)
        read_words = partial(_extract_words, language=ctx.ocr_language)

    try:
        words = read_words(ctx.visual_pil)
    except (pytesseract.TesseractNotFoundError, EnvironmentError) as exc:
        raise ModuleUnavailable(f"tesseract binary not available: {exc}") from exc

    used_pass = "original"
    conflicts = []
    original_words = words
    # Candidate passes run when the first pass is shaky *or* empty. Empty is
    # allowed because tilted or inverted text often yields zero words rather
    # than low-confidence words — but then the rescue bar in _beats applies,
    # so text-free images stay honestly text-free.
    if not words or (_conf_mass(words) / len(words)) < _LOW_CONF:
        gray = _to_gray(ctx.visual_pil)
        for name, image, mapper in _candidates(gray):
            try:
                alt = read_words(image)
            except Exception:  # pragma: no cover - candidates are best-effort
                continue
            alt = _map_words(alt, mapper, extent_limit=ctx.ocr_word_limit if ctx.ocr_word_extents else 0)
            for conflict in _numeric_conflicts(original_words, alt):
                if conflict not in conflicts and len(conflicts) < 20:
                    conflicts.append(conflict)
            if _beats(words, alt):
                words, used_pass = alt, name

    if not words:
        return {"text": "", "lines": [], "paragraphs": [], "line_boxes": [],
                "word_boxes": [], "word_count": 0, "word_boxes_count": 0,
                "word_boxes_truncated": False, "confidence": None,
                "position": None, "size": None, "pass": used_pass,
                **({"word_extents": []} if ctx.ocr_word_extents else {}),
                **({"reading_order": _engine_order_evidence([])} if ctx.ocr_order == "engine" else {})}

    spatial_records = _order_lines(words)
    line_records = (_order_lines(words, order="engine")
                    if ctx.ocr_order == "engine" else spatial_records)
    line_texts = [r["text"] for r in line_records]
    paragraphs = _paragraphs(line_records)
    avg_conf = round(_conf_mass(words) / len(words), 1)

    # Word boxes are already mapped into ctx.visual_pil space (the original image),
    # so normalise against the original visual dimensions.
    img_w, img_h = ctx.visual_pil.size

    def _rel(value: float, extent: int) -> float:
        return round(value / max(extent, 1), 3)

    def boxes(records):
        return [{"text": r["text"],
                 "x0": _rel(r["left"], img_w), "y0": _rel(r["top"], img_h),
                 "x1": _rel(r["right"], img_w), "y1": _rel(r["bottom"], img_h)}
                for r in records]

    line_boxes = boxes(line_records)
    if ctx.ocr_order == "engine":
        ctx.ocr_spatial_line_boxes = boxes(spatial_records)
    word_boxes = [
        {"text": w["text"],
         "cx": _rel(w["left"] + w["width"] / 2, img_w),
         "cy": _rel(w["top"] + w["height"] / 2, img_h)}
        for w in words[:ctx.ocr_word_limit]
    ]

    # Locate and size the largest text element as a representative anchor.
    biggest = max(words, key=lambda w: w["height"])
    cx = biggest["left"] + biggest["width"] / 2
    cy = biggest["top"] + biggest["height"] / 2
    position = region_name(cx, cy, img_w, img_h)
    size = _size_label(biggest["height"], img_h)

    return {
        "text": " ".join(line_texts),
        "lines": line_texts,
        "paragraphs": paragraphs,
        "line_boxes": line_boxes,
        "word_boxes": word_boxes,
        **({"word_extents": [_word_extent(w, img_w, img_h)
                            for w in words[:ctx.ocr_word_limit]]} if ctx.ocr_word_extents else {}),
        "word_count": len(words),
        "word_boxes_count": len(word_boxes),
        "word_boxes_truncated": len(word_boxes) < len(words),
        "confidence": avg_conf,
        "position": position,
        "size": size,
        "pass": used_pass,
        **({"reading_order": _engine_order_evidence(line_records)} if ctx.ocr_order == "engine" else {}),
        **({"numeric_disagreements": conflicts} if conflicts else {}),
    }


def render(data: dict[str, Any]) -> list[str]:
    notice = [ORDER_NOTICE] if "reading_order" in data else []
    if data["word_count"] == 0:
        return [*notice, "text: (none detected)"]
    reliability = "reliable" if (data["confidence"] or 0) >= 75 and not data.get("numeric_disagreements") else "uncertain"
    # Lines join with " / ", paragraph breaks with " // " — one string, but the
    # document's structure survives for the model to read.
    paragraphs = data.get("paragraphs") or [data.get("lines") or [data["text"]]]
    text_repr = " // ".join(" / ".join(para) for para in paragraphs)
    lines = [
        *notice,
        f'text: "{text_repr}"',
        f"confidence: {data['confidence']}% ({reliability})",
        f"position: {data['position']}",
        f"size: {data['size']}",
    ]
    if data.get("word_boxes_truncated"):
        lines.append(f"word centers in JSON: {data['word_boxes_count']} of {data['word_count']}; truncated (line text unaffected)")
    if data.get("numeric_disagreements"):
        lines.append("numeric_disagreements: verify digits against image; OCR passes disagree")
    if data.get("pass") not in (None, "original", "binarized"):
        # Worth a token: the model learns the text was recovered from an
        # inverted or tilted image, which explains residual oddities.
        lines.append(f"recovered_via: {data['pass']} pass")
    if "word_extents" in data:
        lines.append("word extents (normalized engine boxes, not glyph bounds):")
        for word in data["word_extents"]:
            box = word["bbox"]
            bounds = "unavailable" if box is None else ", ".join(f"{v:.6f}" for v in box)
            flag = "" if word["within_image"] else " (not wholly inside image)"
            lines.append(f"  {json.dumps(word['text'], ensure_ascii=False)}: [{bounds}]; "
                         f"engine confidence {word['confidence']}{flag}")
    return lines
