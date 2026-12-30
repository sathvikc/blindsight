"""Locate exact observed OCR token sequences, not authored labels or meanings."""
from __future__ import annotations

import json
from copy import deepcopy
from functools import partial
from os import PathLike
from typing import Any

from .context import MAX_OCR_WORD_LIMIT
from .diagram_words import _extent
from .extractor import SelectionError, extract, _extract_with_runner, extract_selected, validate_ocr_language
from .modules.ocr import _LANGUAGE_INIT_UNVERIFIED, INSTALL_EXTRA

MAX_QUERY_CHARS = 512
MAX_QUERY_WORDS = 32
DEFAULT_MATCH_LIMIT = 8
MAX_MATCH_LIMIT = 32
MAX_GAP_RATIO = 1000
MAX_TEXT_BATCH_QUERIES = 8
# The single-query maximum is 32 tokens × 32 returned matches.
MAX_TEXT_BATCH_WORD_SLOTS = MAX_QUERY_WORDS * MAX_MATCH_LIMIT


def validate_text_query(query: str, match_limit: int, max_gap_ratio: float | None) -> tuple[str, ...]:
    if not isinstance(query, str) or len(query) > MAX_QUERY_CHARS:
        raise SelectionError(f"query must be text of at most {MAX_QUERY_CHARS} characters")
    try:
        query.encode("utf-8")
    except UnicodeError as exc:
        raise SelectionError("query must be valid Unicode text") from exc
    tokens = tuple(query.split())
    if not tokens or len(tokens) > MAX_QUERY_WORDS or "\x00" in query:
        raise SelectionError(f"query must contain 1–{MAX_QUERY_WORDS} nonempty words without NUL")
    if type(match_limit) is not int or not 1 <= match_limit <= MAX_MATCH_LIMIT:
        raise SelectionError(f"match_limit must be an integer from 1 to {MAX_MATCH_LIMIT}")
    if max_gap_ratio is not None and (type(max_gap_ratio) not in (int, float)
            or not 0 <= max_gap_ratio <= MAX_GAP_RATIO):
        raise SelectionError(f"max_gap_ratio must be a finite number from 0 to {MAX_GAP_RATIO}")
    return tokens



def validate_text_queries(queries: list[str], match_limit: int, max_gap_ratio: float | None) -> list[tuple[str, ...]]:
    """Validate the whole requested response envelope before any source work."""
    if type(queries) is not list or not 1 <= len(queries) <= MAX_TEXT_BATCH_QUERIES:
        raise SelectionError(f"queries must be a list of 1–{MAX_TEXT_BATCH_QUERIES} literal strings")
    tokens = []
    for i, query in enumerate(queries, start=1):
        try:
            tokens.append(validate_text_query(query, match_limit, max_gap_ratio))
        except SelectionError as exc:
            raise SelectionError(f"query {i}: {exc}") from None
    if sum(map(len, tokens)) * match_limit > MAX_TEXT_BATCH_WORD_SLOTS:
        raise SelectionError(f"batch exceeds {MAX_TEXT_BATCH_WORD_SLOTS} requested word slots; "
                             "reduce match_limit or split the queries")
    return tokens


def _linked_lines(data: dict):
    """Verify the engine-order prefix, without guessing line or word membership.

    Multiple whitespace-separated tokens in one engine record cannot be given
    separate word boxes. The text is still observed, but their positions aren't.
    """
    words, boxes = data["word_extents"], data["word_boxes"]
    at = 0
    broken = False
    for line in data["line_boxes"]:
        tokens = line["text"].split()
        extents: list[dict | None] = [None] * len(tokens)
        pos = 0
        while not broken and at < len(words) and pos < len(tokens):
            word = words[at]
            parts = word["text"].split()
            if not parts or boxes[at]["text"] != word["text"] or tokens[pos:pos+len(parts)] != parts:
                broken = True
                extents = [None] * len(tokens)
                break
            if len(parts) == 1:
                extents[pos] = word
            pos += len(parts)
            at += 1
        yield tokens, extents


def _grid_box(word: dict, width: int, height: int, scale: int) -> tuple[int, ...] | None:
    """Recover the emitted original/2x OCR pixel grid, not an approximate hull."""
    l, t, r, b = word["bbox"]
    if word["quad"] != [[l,t],[r,t],[r,b],[l,b]]:
        return None
    dimensions = (width*scale, height*scale, width*scale, height*scale)
    values = (l,t,r,b)
    grid = tuple(round(value * extent) for value, extent in zip(values, dimensions))
    # _word_extent divides original integer or 2x half-pixel edge coordinates
    # by the image dimensions. Accept only exact representability by those
    # grid points; never snap a deskewed or arbitrary fractional rectangle.
    if any(index / extent != value for index, extent, value in zip(grid, dimensions, values)):
        return None
    return grid


def _gap_ratio(words: list[dict], width: int, height: int, pass_name: str) -> float | None:
    """Maximum positive horizontal pixel gap / larger adjacent word-box height.

    Only axis-aligned, left-to-right, vertically overlapping rectangles on the
    winning original or 2x binarized/inverted OCR grid support this diagnostic.
    Subtract and compare integer grid edges, then divide once. A gap exactly
    equal to the caller's floating-point limit remains inclusive, without a
    broad tolerance that would also admit the immediately lower limit.
    """
    if len(words) == 1:
        return 0.0
    if pass_name == "original":
        scale = 1
    elif pass_name in ("binarized", "inverted"):
        scale = 2  # OCR _UPSCALE maps candidate edges onto half-pixels.
    else:
        return None
    boxes = [_grid_box(word, width, height, scale) for word in words]
    if any(box is None for box in boxes):
        return None
    numerator, denominator = 0, 1
    for (l,t,r,b), (L,T,R,B) in zip(boxes, boxes[1:]):
        if l+r >= L+R or max(t,T) >= min(b,B):
            return None
        n, d = max(0, L-r), max(b-t,B-T)
        if n*denominator > numerator*d:
            numerator, denominator = n, d
    return numerator / denominator


def _candidate(extents: list[dict | None], width: int, height: int,
               max_gap_ratio: float | None, pass_name: str) -> dict:
    # Only full measured, in-raster word geometry supports a union rectangle.
    # Do not invent a rectangle from a line box or a word center.
    if any(w is None for w in extents):
        return {"status": "unlocated", "reason": "word_link_unavailable", "gap_ratio": None}
    try:
        valid = all(_extent(w) is not None and w["within_image"] for w in extents)
    except ValueError:
        valid = False
    if not valid:
        return {"status": "unlocated", "reason": "word_extent_unavailable", "gap_ratio": None}
    words = [{k: w[k] for k in ("text", "confidence", "quad", "bbox")} for w in extents]
    boxes = [w["bbox"] for w in words]
    gap = _gap_ratio(words, width, height, pass_name)
    out = {"status": "located", "bbox": [min(b[0] for b in boxes), min(b[1] for b in boxes),
                                         max(b[2] for b in boxes), max(b[3] for b in boxes)],
           "words": words, "gap_ratio": gap}
    if max_gap_ratio is not None:
        out["gap_policy"] = ("not_measured" if gap is None else
                             "within_limit" if gap <= max_gap_ratio else "exceeds_limit")
    return out


def project_text_locations(descriptor, tokens: tuple[str, ...], match_limit: int,
                           max_gap_ratio: float | None, *, ocr_language: str | None = None) -> dict[str, Any]:
    """Project an internal engine-order descriptor; no additional OCR call."""
    out = {"source": descriptor.source, "width": descriptor.width, "height": descriptor.height,
           "query": " ".join(tokens), "match_limit": match_limit, "max_gap_ratio": max_gap_ratio,
           "method": "exact-observed-ocr-tokens", "matches": []}
    if ocr_language is not None:
        out["ocr_language"] = ocr_language
    for name in ("region", "source_frame", "source_page", "source_orientation", "image_view", "color_view"):
        value = getattr(descriptor, name)
        if value is not None:
            out[name] = value
    ocr = descriptor.get("ocr")
    if ocr is None or not ocr.available:
        # Do not echo arbitrary OCR exception text in a query-specific result.
        reason = "OCR unavailable or failed; check OCR installation and source"
        if ocr is not None and ocr.note == "pytesseract is not installed (pip install pytesseract)":
            reason = f"OCR unavailable: install the {INSTALL_EXTRA} and system Tesseract"
        elif ocr is not None and isinstance(ocr.note, str) and ocr.note.startswith("tesseract binary not available:"):
            reason = "OCR unavailable: check system Tesseract installation and PATH"
        elif ocr is not None and ocr_language is not None and ocr.note == _LANGUAGE_INIT_UNVERIFIED:
            reason = f"OCR unavailable: could not verify requested language {ocr_language!r}; check Tesseract and its installed language data"
        return {**out, "status": "ocr_unavailable", "reason": reason}
    data = ocr.data
    count = 0
    for line, (observed, extents) in enumerate(_linked_lines(data)):
        for start in range(len(observed)-len(tokens)+1):
            if tuple(observed[start:start+len(tokens)]) != tokens:
                continue
            count += 1
            if len(out["matches"]) < match_limit:
                match = _candidate(extents[start:start+len(tokens)], descriptor.width, descriptor.height, max_gap_ratio, data["pass"])
                if max_gap_ratio is not None and match["status"] == "unlocated":
                    match["gap_policy"] = "not_measured"
                out["matches"].append({"line": line, **match})
    return {**out, "status": "observed", "observed_match_count": count, "matches_truncated": count > match_limit,
            "ocr_word_count": data["word_count"], "word_boxes_count": data["word_boxes_count"],
            "word_boxes_truncated": data["word_boxes_truncated"], "ocr_confidence": data["confidence"],
            "ocr_pass": data["pass"], "numeric_disagreements": bool(data.get("numeric_disagreements"))}


def _location_descriptor(path, *, crop, frame_index, page_index, coordinate_frame,
                         color_mode, ocr_language):
    options = dict(modules=["ocr"], ocr_word_limit=MAX_OCR_WORD_LIMIT, ocr_word_extents=True,
                   ocr_order="engine", crop=crop, frame_index=frame_index, page_index=page_index,
                   coordinate_frame=coordinate_frame, color_mode=color_mode)
    if ocr_language is None:
        return extract(path, **options)
    return _extract_with_runner(path, **options,
                                runner=partial(extract_selected, ocr_language=ocr_language))


def locate_text(path: str | PathLike[str], query: str, *, match_limit: int = DEFAULT_MATCH_LIMIT,
                max_gap_ratio: float | None = None, crop=None, frame_index: int = 0,
                page_index: int | None = None, coordinate_frame: str = "native",
                color_mode: str = "decoded", ocr_language: str | None = None) -> dict[str, Any]:
    """Return bounded exact observed-token candidates and measured word geometry.

    Whitespace is normalized; case, punctuation and Unicode spelling aren't.
    Matches never cross an emitted engine line. No match proves absence or
    authorship. The optional horizontal gap policy reports, never removes, hits.
    Only the first 2,000 OCR words are eligible for geometry; text beyond that
    cap can still yield an explicitly unlocated candidate. Crop geometry is local.
    Optional ocr_language requests one or two locally installed Tesseract language
    codes in caller order; the default engine language is unchanged.
    """
    tokens = validate_text_query(query, match_limit, max_gap_ratio)
    language = validate_ocr_language(ocr_language)
    descriptor = _location_descriptor(path, crop=crop, frame_index=frame_index, page_index=page_index,
                                      coordinate_frame=coordinate_frame, color_mode=color_mode, ocr_language=language)
    return project_text_locations(descriptor, tokens, match_limit, max_gap_ratio, ocr_language=language)



def project_text_locations_batch(descriptor, queries: list[tuple[str, ...]],
                                 match_limit: int, max_gap_ratio: float | None, *,
                                 ocr_language: str | None = None) -> dict[str, Any]:
    # Projections share the transcript's mutable geometry/source metadata.
    # Separate each result's nested values so caller edits cannot affect another.
    return {"results": [deepcopy(project_text_locations(descriptor, tokens, match_limit, max_gap_ratio, ocr_language=ocr_language))
                        for tokens in queries]}


def locate_text_batch(path: str | PathLike[str], queries: list[str], *,
                      match_limit: int = DEFAULT_MATCH_LIMIT, max_gap_ratio: float | None = None,
                      crop=None, frame_index: int = 0, page_index: int | None = None,
                      coordinate_frame: str = "native", color_mode: str = "decoded",
                      ocr_language: str | None = None) -> dict[str, Any]:
    """Locate 1–8 ordered literal queries on one existing OCR extraction.

    The same single-query options and result shape apply to every item.
    The requested word slots (total normalized query tokens × match_limit)
    may not exceed 1,024. Duplicates are preserved. No cross-call cache;
    ordinary OCR recovery passes, geometry limits and unavailable states apply.
    An explicit ocr_language choice is shared by every query and recovery pass.
    """
    tokens = validate_text_queries(queries, match_limit, max_gap_ratio)
    language = validate_ocr_language(ocr_language)
    descriptor = _location_descriptor(path, crop=crop, frame_index=frame_index, page_index=page_index,
                                      coordinate_frame=coordinate_frame, color_mode=color_mode, ocr_language=language)
    return project_text_locations_batch(descriptor, tokens, match_limit, max_gap_ratio, ocr_language=language)


def render_text_locations(result: dict) -> str:
    lines = [f'Observed OCR tokens: {result["query"]!r}',
             f'Source raster: {result["width"]}x{result["height"]}',
             'Evidence only: not proof of an authored phrase or absence.']
    if "ocr_language" in result:
        lines.append(f'requested OCR language: {result["ocr_language"]}')
    for name in ("source_frame", "source_page", "source_orientation", "image_view", "color_view", "region"):
        if name in result:
            lines.append(name + ": " + json.dumps(result[name]))
    if result["status"] == "ocr_unavailable":
        return "\n".join([*lines, result["reason"]])
    lines.append(f'{result["observed_match_count"]} observed candidates; {len(result["matches"])} returned.')
    if result["word_boxes_truncated"]:
        lines.append('Word geometry capped; later matches may be unlocated.')
    if result["numeric_disagreements"]:
        lines.append('OCR passes disagreed on some digits; verify against the image.')
    for match in result["matches"]:
        lines.append(json.dumps(match, ensure_ascii=False))
    return "\n".join(lines)


def render_text_locations_batch(result: dict) -> str:
    return "\n\n".join(f"Query {i}\n{render_text_locations(item)}"
                       for i, item in enumerate(result["results"], start=1))
