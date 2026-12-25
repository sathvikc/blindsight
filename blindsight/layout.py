"""Cross-module layout linking: connect OCR text to the regions it sits in.

OCR and regions each report positions, but separately they leave the model to
*assume* the association — that a title belongs to the chart, that "Save" is
the label of the blue button, that "Q1" names the first bar. This pass makes
those associations measured instead of assumed. It runs in the orchestrator after both OCR
and regions produced content. Coordinates on both sides are relative
(fractions of the image). Linking uses geometry, with private connected-
component occupancy from segmentation for large, sparse regions:

- each prominent text line is matched to the smallest region containing its
  centre, unless a large, sparse component has insufficient horizontal support
  near the line. A bounding box around an L-shaped rail can enclose unrelated
  content; its actual pixels provide a conservative veto.
- baseline elements (bars) get the OCR word sitting just below each of them
  as a label, turning "blue h=29%" plus a separate "Q1 Q2 Q3" into a measured
  "blue=Q1".
"""

from __future__ import annotations

from typing import Any

from .context import DEFAULT_OCR_WORD_LIMIT
import math

import numpy as np

from .descriptor import ModuleResult

NAME = "layout"
TITLE = "Layout"

_MAX_LINKS = 8
_MAX_TEXT = 40
_SPARSE_COLUMN_SUPPORT = 2 / 3  # reject merged rail/content lines, preserve valid rail labels
_MASK_ROW_PADDING = 2  # segmentation pixels around glyph holes
_LABEL_BELOW = 0.15  # a bar's label sits within 15% of image height below it


def _trunc(text: str) -> str:
    return text if len(text) <= _MAX_TEXT else text[:_MAX_TEXT - 1] + "…"


def _sparse_support(line: dict[str, Any], mask: np.ndarray) -> bool:
    """Does a sparse component occupy columns near this line?

    Use vertical padding to tolerate text pixels cutting holes in the colour
    component. This is a one-way evidence check, not segmentation of text or
    proof of any semantic association.
    """
    h, w = mask.shape
    x0 = max(0, min(w, math.floor(line["x0"] * w)))
    x1 = max(0, min(w, math.ceil(line["x1"] * w)))
    y0 = max(0, min(h, math.floor(line["y0"] * h) - _MASK_ROW_PADDING))
    y1 = max(0, min(h, math.ceil(line["y1"] * h) + _MASK_ROW_PADDING))
    if x1 <= x0 or y1 <= y0:
        return False
    columns = mask[y0:y1, x0:x1].any(axis=0)
    return float(columns.mean()) >= _SPARSE_COLUMN_SUPPORT


def _link_lines(line_boxes: list[dict[str, Any]],
                regions: list[dict[str, Any]],
                masks: list[np.ndarray | None] | None = None) -> list[dict[str, Any]]:
    links: list[dict[str, Any]] = []
    for line in line_boxes[:_MAX_LINKS]:
        cx = (line["x0"] + line["x1"]) / 2
        cy = (line["y0"] + line["y1"]) / 2
        containing = [
            (i, r) for i, r in enumerate(regions)
            if not r["background"]
            and r["bbox"][0] <= cx <= r["bbox"][2]
            and r["bbox"][1] <= cy <= r["bbox"][3]
        ]
        if not containing:
            # Text sitting only on the page background ("on white") adds
            # nothing beyond what OCR already says — skip it.
            continue
        # The smallest containing region is the most specific home for the
        # text (a button inside a card inside the page background).
        index, region = min(containing, key=lambda item: item[1]["area_frac"])
        # Do not substitute a different region when the geometric winner is
        # unsupported: the line could span several independent surfaces.
        if masks is not None and masks[index] is not None:
            if not _sparse_support(line, masks[index]):
                continue
        links.append({
            "text": _trunc(line["text"]),
            "region": region["name"],
            "position": region["position"],
        })
    return links


def _label_baseline(group: dict[str, Any],
                    word_boxes: list[dict[str, Any]]) -> list[str | None] | None:
    """Per-element labels: the OCR word directly below each aligned element."""
    baseline = group["baseline"]
    labels: list[str | None] = []
    for element in group["elements"]:
        below = [
            w for w in word_boxes
            if element["x0"] <= w["cx"] <= element["x1"]
            and baseline - 0.02 <= w["cy"] <= baseline + _LABEL_BELOW
        ]
        below.sort(key=lambda w: w["cy"])
        labels.append(_trunc(below[0]["text"]) if below else None)
    if sum(label is not None for label in labels) < 2:
        return None
    return labels


def build(results: list[ModuleResult],
          masks: list[np.ndarray | None] | None = None, *,
          spatial_line_boxes: list[dict[str, Any]] | None = None) -> ModuleResult | None:
    """Derive the layout section, or ``None`` when there is nothing to link.

    Contract: an *available* OCR result always carries ``line_boxes`` and
    ``word_boxes``; an available regions result always carries ``regions``
    and ``baseline_groups``. Those keys are accessed directly so that a
    renamed payload key fails loudly (KeyError in the test suite) instead of
    silently making this section vanish. ``None`` is reserved for the
    legitimate cases: a module missing or genuinely empty content.
    """
    by_name = {r.name: r for r in results if r.available}
    ocr = by_name.get("ocr")
    reg = by_name.get("regions")
    if ocr is None or reg is None:
        return None

    line_boxes = ocr.data["line_boxes"]
    # Explicit engine-order text must not change which geometric associations
    # get the existing first-eight spatial priority.
    if spatial_line_boxes is not None:
        line_boxes = spatial_line_boxes
    regions = reg.data["regions"]
    if not line_boxes or not regions:
        return None

    links = _link_lines(line_boxes, regions, masks)

    labeled_groups: list[dict[str, Any]] = []
    word_boxes = ocr.data["word_boxes"][:DEFAULT_OCR_WORD_LIMIT]
    for group in reg.data["baseline_groups"]:
        labels = _label_baseline(group, word_boxes)
        if labels is None:
            continue
        labeled_groups.append({
            "labels": [
                {"name": e["name"], "label": label}
                for e, label in zip(group["elements"], labels)
            ],
        })

    if not links and not labeled_groups:
        return None

    return ModuleResult(
        name=NAME,
        title=TITLE,
        available=True,
        data={"links": links, "baseline_labels": labeled_groups},
        render=render,
    )


def render(data: dict[str, Any]) -> list[str]:
    lines: list[str] = []
    for link in data["links"]:
        lines.append(
            f'"{link["text"]}" inside {link["region"]} region ({link["position"]})'
        )
    for group in data["baseline_labels"]:
        pairs = ", ".join(
            f"{entry['name']}={entry['label'] or '?'}" for entry in group["labels"]
        )
        lines.append(f"baseline labels left->right: {pairs}")
    return lines
