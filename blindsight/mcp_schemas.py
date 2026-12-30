"""Schemas for opt-in MCP JSON-only results.

Validate transport evidence, not truth: nested module data is intentionally
open (optional measured fields and third-party modules have their own contracts).
There is no cross-tool confidence score.
"""
from __future__ import annotations

from typing import Any

from .color_regions import _MAX_BATCH_QUERIES, _MAX_SIDE, _MAX_PIXELS
from .color_runs import MAX_STRIPS, MAX_RUNS_PER_STRIP
from .color_connectivity import MAX_POINTS
from .color_palette import MAX_COLOR_LIMIT
from .text_locations import MAX_MATCH_LIMIT, MAX_GAP_RATIO, MAX_QUERY_WORDS, MAX_TEXT_BATCH_QUERIES
from .extractor import MAX_OCR_LANGUAGE_CHARS, OCR_LANGUAGE_PATTERN
from .image_occurrences import _MAX_RESULTS, _EXACT_FULL_CHECK_CAP, _EXACT_PIXEL_BUDGET


def _object(properties: dict, required=None, **extra) -> dict:
    return {"type": "object", "properties": properties,
            "required": list(properties) if required is None else required, **extra}


def _array(items: dict, length: int | None = None, **extra) -> dict:
    return {"type": "array", "items": items,
            **({"minItems": length, "maxItems": length} if length is not None else {}),
            **extra}


def _enum(*values: str) -> dict:
    return {"type": "string", "enum": list(values)}


def _state(status: str, *required: str, **properties) -> dict:
    return {"properties": {"status": {"const": status}, **properties},
            "required": ["status", *required]}


_INT = {"type": "integer"}
_COUNT = {"type": "integer", "minimum": 0}
_SIZE = _array({"type": "integer", "minimum": 1}, 2)
_NUMBER = {"type": "number"}
_FRACTION = {"type": "number", "minimum": 0, "maximum": 1}
_TEXT = {"type": "string"}
_BOOL = {"type": "boolean"}
_BOX = _array(_COUNT, 4)
_BBOX = _array(_FRACTION, 4)
_POINT = _array(_NUMBER, 2)
_QUAD = _array(_POINT, 4)  # transformed corners may extend outside the image
_RGB = _array({"type": "integer", "minimum": 0, "maximum": 255}, 3)
_REASON = {"type": "string", "minLength": 1}
_FRAME = _object({
    "format": _TEXT, "animation_status": _TEXT, "decoder_frame_index": _COUNT,
    "animation_frame_index": {"type": ["integer", "null"]}, "frame_role": _TEXT,
    "has_default_image": _BOOL, "decoder_frame_count": {"type": ["integer", "null"]},
    "duration_ms": {"type": ["number", "null"]}, "loop_field": {"type": ["integer", "null"]},
    "loop_field_kind": _TEXT,
})
_ORIENTATION = _object({
    "code": {"type": ["integer", "null"]}, "valid": {"type": ["boolean", "null"]},
    "transform": {"type": ["string", "null"]}, "encoded_size": _SIZE,
    "display_size": {"anyOf": [_SIZE, {"type": "null"}]}, "decoded_size": _SIZE,
    "coordinate_frame": _enum("encoded-image-normalized", "display-image-normalized"),
    "exif_applied": _BOOL, "requested_frame": _enum("display"), "applied_by": _TEXT,
    "analyzed_size": _SIZE,
}, ["code", "valid", "transform", "encoded_size", "display_size", "decoded_size",
    "coordinate_frame", "exif_applied"])
_PAGE = _object({"format": {"const": "TIFF"}, "ifd_index": {"type": "integer", "minimum": 0, "maximum": 511},
                 "next_ifd_present": _BOOL, "coordinate_frame": {"const": "page-local-decoder-normalized"}})
_REGION = _object({
    "original_width": {"type": "integer", "minimum": 1},
    "original_height": {"type": "integer", "minimum": 1},
    "box_pixels": _BOX,
    "coordinate_frame": _enum("crop-local-encoded", "crop-local-display", "crop-local-tiff-page"),
    "page_index": {"type": "integer", "minimum": 0, "maximum": 511},
    "exif_applied": _BOOL, "requested_frame": _enum("display"),
}, ["original_width", "original_height", "box_pixels", "coordinate_frame", "exif_applied"])
_MODULE = _object({
    "title": _TEXT, "available": _BOOL, "note": {"type": ["string", "null"]},
    "data": {"type": "object", "description": "Module-specific measured data; absent or truncated evidence is not proof of absence."},
})
_DESCRIPTOR_PROPERTIES = {
    "source": _TEXT, "width": {"type": "integer", "minimum": 1},
    "height": {"type": "integer", "minimum": 1},
    "source_frame": _FRAME, "source_page": _PAGE, "source_orientation": _ORIENTATION,
    "image_view": _object({"alpha_composite": {"const": "#ffffff"}, "alpha_zero_pixels": _COUNT,
                           "alpha_partial_pixels": _COUNT, "alpha_opaque_pixels": _COUNT}),
    "color_view": _object({"method": {"const": "embedded-icc-matrix-to-srgb"},
                            "source_color_space": _enum("RGB", "GRAY"),
                            "output_color_space": {"const": "sRGB"},
                            "rendering_intent": {"const": "relative-colorimetric"},
                            "profile_version_major": {"enum": [2, 4]},
                            "profile_bytes": {"type": "integer", "minimum": 132, "maximum": 1048576}}),
    "modules": {"type": "object", "additionalProperties": _MODULE},
}
_DESCRIPTOR = _object(_DESCRIPTOR_PROPERTIES, ["source", "width", "height", "modules"])
_CROP = _object({**_DESCRIPTOR_PROPERTIES, "region": _REGION},
                ["source", "width", "height", "modules", "region"])

_PAIR = {"query_size": _SIZE, "reference_size": _SIZE, "method": _TEXT,
         "coordinate_frame": _TEXT, "exif_applied": {"const": False}}
_PIXELS = _object({
    "coverage": _FRACTION, "mean_absolute_rgb_error": _NUMBER,
    "max_grid_mean_rgb_error": _NUMBER, "edge_mean_rgb_error": _NUMBER, "edge_pixel_count": _COUNT,
    "excluded_fraction": _FRACTION, "excluded_regions": _COUNT,
}, ["coverage", "mean_absolute_rgb_error", "max_grid_mean_rgb_error", "edge_mean_rgb_error", "edge_pixel_count"])
_LOCATION_EVIDENCE = _object({
    "inlier_count": _COUNT, "distinct_matches": _COUNT,
    "median_residual_reference_working_px": _NUMBER,
    "max_residual_reference_working_px": _NUMBER, "query_inlier_hull_fraction": _FRACTION,
    "query_occupied_grid_cells": _COUNT, "pixels": _PIXELS,
    "observed_correspondences": _array(_object({"query": _POINT, "reference": _POINT})),
})
_LOCATION = _object({
    **_PAIR, "coordinate_frame": {"const": "encoded-image-normalized"},
    "status": _enum("mapped", "abstain"), "reason": _REASON,
    "query_working_size": _SIZE, "reference_working_size": _SIZE,
    "query_source_frame": _FRAME, "reference_source_frame": _FRAME,
    "query_to_reference": _array(_array(_NUMBER, 3), 2), "reference_quad": _QUAD,
    "evidence": _LOCATION_EVIDENCE, "exact_duplicate_boxes": _array(_BOX, 2),
}, [*_PAIR, "status", "query_working_size", "reference_working_size"],
    oneOf=[_state("mapped", "query_to_reference", "reference_quad", "evidence"),
           _state("abstain", "reason")])
_CHANGE = _object({
    "status": _enum("compared", "abstain"), "location": _LOCATION, "reason": _REASON,
    "regions": _array(_object({
        "query_bbox": _BBOX, "reference_quad": _QUAD, "sampled_pixels": _COUNT,
        "core_pixels": _COUNT, "mean_local_rgb_residual": _NUMBER, "max_local_rgb_residual": _NUMBER,
        "witness": _object({"query": _POINT, "local_rgb_residual": _NUMBER,
                            "query_smoothed_rgb": _RGB, "aligned_reference_smoothed_rgb": _RGB}),
    })),
    "region_count": _COUNT, "regions_truncated": _BOOL, "checked_query_fraction": _FRACTION,
    "minimum_region_pixels": _COUNT, "comparison_working_size": _SIZE, "method": _TEXT,
}, ["status", "location"],
    oneOf=[_state("compared", "regions", "region_count", "regions_truncated",
                  "checked_query_fraction", "minimum_region_pixels", "comparison_working_size", "method"),
           _state("abstain", "reason")])
_APPEARANCE_OCCURRENCES = _object({
    **_PAIR, "method": {"const": "same_scale_rgb_pixel_witness"}, "coordinate_frame": {"const": "encoded-image-pixel-edges"},
    "status": _enum("matches", "no_match", "abstain"), "reason": _REASON,
    "matches": _array(_object({"box_pixels": _BOX, "reference_bbox": _BBOX,
                               "correlation": _NUMBER, "mean_rgb_error": _NUMBER,
                               "fraction_max_channel_error_gt35": _FRACTION,
                               "worst_tile_mean_rgb_error": _NUMBER})),
    "proposal_count": _COUNT,
}, [*_PAIR, "status", "matches", "proposal_count"],
    oneOf=[_state("matches", matches={"minItems": 1}),
           _state("no_match", matches={"maxItems": 0}),
           _state("abstain", "reason", matches={"maxItems": 0})])
_EXACT_OCCURRENCES = _object({
    "query_size": {"anyOf": [_SIZE, {"type": "null"}]},
    "reference_size": {"anyOf": [_SIZE, {"type": "null"}]},
    "method": {"const": "native_rgb8_exact_window"},
    "coordinate_frame": {"const": "encoded-image-pixel-edges"},
    "exif_applied": {"const": False}, "color_space": {"const": "decoded-rgb8"},
    "status": _enum("complete", "incomplete", "abstain"),
    "reason": _REASON, "reason_source": _enum("query", "reference"),
    "matches": _array(_object({"box_pixels": _BOX}, additionalProperties=False), maxItems=_MAX_RESULTS),
    "preview_truncated": _BOOL, "full_checks": {"type": "integer", "minimum": 0, "maximum": _EXACT_FULL_CHECK_CAP},
    "checked_pixels": {"type": "integer", "minimum": 0, "maximum": _EXACT_PIXEL_BUDGET},
    "count": _COUNT, "verified_count_lower_bound": _COUNT,
}, [*_PAIR, "color_space", "status", "matches"], additionalProperties=False,
    oneOf=[
        {**_state("complete", "count", "preview_truncated", "full_checks", "checked_pixels",
                  query_size=_SIZE, reference_size=_SIZE),
         "not": {"anyOf": [{"required": [key]} for key in ("verified_count_lower_bound", "reason", "reason_source")]}},
        {**_state("incomplete", "verified_count_lower_bound", "reason", "preview_truncated", "full_checks", "checked_pixels",
                  query_size=_SIZE, reference_size=_SIZE, reason={"const": "work_cap"}),
         "not": {"anyOf": [{"required": [key]} for key in ("count", "reason_source")]}},
        {**_state("abstain", "reason", "reason_source", matches={"maxItems": 0}),
         "not": {"anyOf": [{"required": [key]} for key in ("count", "verified_count_lower_bound", "preview_truncated", "full_checks", "checked_pixels")]}},
    ])
_OCCURRENCES = {"type": "object", "oneOf": [_APPEARANCE_OCCURRENCES, _EXACT_OCCURRENCES]}
_VIEWPORT = _object({
    "first_size": _SIZE, "second_size": _SIZE, "method": _TEXT,
    "coordinate_frame": {"const": "encoded-image-pixel-edges"}, "exif_applied": {"const": False},
    "status": _enum("aligned", "identical_raster", "abstain"), "reason": _REASON,
    "offset": _INT, "first_overlap": _BOX, "second_overlap": _BOX,
    "supported": _BOOL, "matched_tiles": _COUNT, "eligible_tiles": _COUNT,
    "excluded_fixed_tiles": _COUNT, "informative_tiles": _COUNT, "matched_area": _COUNT,
    "matched_overlap_fraction": _FRACTION, "mean_matched_tile_error": {"type": ["number", "null"]},
    "sample_tiles": _array(_object({"first": _BOX, "second": _BOX, "mean_rgb_error": _NUMBER,
                                    "fraction_error_gt24": _FRACTION})),
    "proposal_votes": _COUNT, "candidate_count": _COUNT, "patch_count": _COUNT,
    "repetitive_patches": _COUNT, "competing_offsets": _array(_INT),
}, ["first_size", "second_size", "method", "coordinate_frame", "exif_applied", "status"],
    oneOf=[_state("aligned", "offset", "first_overlap", "second_overlap", "supported",
                  "matched_tiles", "eligible_tiles", "excluded_fixed_tiles", "informative_tiles",
                  "matched_area", "matched_overlap_fraction", "mean_matched_tile_error",
                  "sample_tiles", "proposal_votes", "candidate_count", "patch_count", "repetitive_patches"),
           _state("identical_raster", "reason"), _state("abstain", "reason")])
_NULL_COUNT = {"type": ["integer", "null"], "minimum": 0}
_COLOR = _object({
    "color": {"type": "string", "pattern": "^#[0-9a-f]{6}$"}, "tolerance": _COUNT, "min_pixels": _COUNT,
    "connectivity": {"const": 8}, "color_space": {"const": "decoded-rgb8"}, "alpha_canvas": {"const": "#ffffff"},
    "coordinate_frame": _enum("decoded-image-pixel-edges", "crop-local-decoded-image-pixel-edges"),
    "exif_applied": {"const": False},
    "region": _object({"original_width": {"type": "integer", "minimum": 1},
                       "original_height": {"type": "integer", "minimum": 1},
                       "box_pixels": _BOX}),
    "image_size": {"anyOf": [_SIZE, {"type": "null"}]},
    "status": _enum("measured", "no_match", "component_cap", "abstain"), "reason": _REASON,
    "matched_pixels": _NULL_COUNT, "matched_fraction": {"type": ["number", "null"], "minimum": 0, "maximum": 1},
    "components": _NULL_COUNT, "eligible_components": _NULL_COUNT, "regions_complete": _BOOL,
    "regions": _array(_object({"box_pixels": _BOX, "pixels": _COUNT, "bbox": _BBOX})),
}, ["color", "tolerance", "min_pixels", "connectivity", "color_space", "alpha_canvas",
    "coordinate_frame", "exif_applied", "image_size", "status", "matched_pixels", "matched_fraction",
    "components", "eligible_components", "regions_complete", "regions"],
    allOf=[{"if": {"properties": {"coordinate_frame": {"const": "crop-local-decoded-image-pixel-edges"}}},
            "then": {"required": ["region"], "properties": {"status": {"not": {"const": "abstain"}},
                                                            "image_size": _SIZE}},
            "else": {"not": {"required": ["region"]}}}],
    oneOf=[_state("measured", matched_pixels={"type": "integer", "minimum": 1}, regions_complete={"const": True}),
           _state("no_match", matched_pixels={"const": 0}, regions_complete={"const": True}, regions={"maxItems": 0}),
           _state("component_cap", "reason", matched_pixels={"type": "integer", "minimum": 1},
                  regions_complete={"const": False}, regions={"maxItems": 0}),
           _state("abstain", "reason", matched_pixels={"type": "null"},
                  matched_fraction={"type": "null"}, components={"type": "null"},
                  eligible_components={"type": "null"}, regions_complete={"const": False},
                  regions={"maxItems": 0})])


_PIXEL_CHANGES = _object({
    "method": _enum("same_coordinate_decoded_rgb8", "same_coordinate_decoded_gray16",
                    "same_coordinate_decoded_rgb8_threshold"),
    "channel_tolerance": {"type": "integer", "minimum": 0, "maximum": 254},
    "coordinate_frame": _enum("decoded-image-pixel-edges", "crop-local-decoded-image-pixel-edges"),
    "exif_applied": {"const": False}, "color_space": _enum("decoded-rgb8", "decoded-gray16"),
    "connectivity": {"const": 8}, "first_size": {"anyOf": [_SIZE, {"type": "null"}]},
    "second_size": {"anyOf": [_SIZE, {"type": "null"}]},
    "image_size": {"anyOf": [_SIZE, {"type": "null"}]},
    "region": _object({"original_width": {"type": "integer", "minimum": 1},
                       "original_height": {"type": "integer", "minimum": 1},
                       "box_pixels": _BOX}, additionalProperties=False),
    "status": _enum("compared", "component_cap", "abstain"), "reason": _REASON,
    "reason_source": _enum("first", "second"), "changed_pixels": _NULL_COUNT,
    "changed_fraction": {"type": ["number", "null"], "minimum": 0, "maximum": 1},
    "components": _NULL_COUNT, "regions_complete": _BOOL,
    "regions": _array(_object({"box_pixels": _BOX, "pixels": {"type": "integer", "minimum": 1},
                               "bbox": _BBOX}, additionalProperties=False), maxItems=128),
}, ["method", "coordinate_frame", "exif_applied", "color_space", "connectivity",
    "first_size", "second_size", "image_size", "status", "changed_pixels", "changed_fraction",
    "components", "regions_complete", "regions"], additionalProperties=False,
    allOf=[
        {"if": {"properties": {"method": {"const": "same_coordinate_decoded_gray16"}}},
         "then": {"properties": {"color_space": {"const": "decoded-gray16"}},
                  "not": {"required": ["channel_tolerance"]}},
         "else": {"properties": {"color_space": {"const": "decoded-rgb8"}}}},
        {"if": {"properties": {"method": {"const": "same_coordinate_decoded_rgb8_threshold"}}},
         "then": {"required": ["channel_tolerance"], "properties": {"channel_tolerance": {"minimum": 1}}},
         "else": {"properties": {"channel_tolerance": {"const": 0}}}},
        {"if": {"properties": {"coordinate_frame": {"const": "crop-local-decoded-image-pixel-edges"}}},
         "then": {"required": ["region"], "properties": {"status": {"not": {"const": "abstain"}}}},
         "else": {"not": {"required": ["region"]}}},
        {"if": {"properties": {"status": {"const": "compared"}}},
         "then": {"not": {"anyOf": [{"required": ["reason"]}, {"required": ["reason_source"]}]}}},
        {"if": {"properties": {"status": {"const": "component_cap"}}},
         "then": {"not": {"required": ["reason_source"]}}},
    ], oneOf=[
        _state("compared", first_size=_SIZE, second_size=_SIZE, image_size=_SIZE,
               changed_pixels={"const": 0}, changed_fraction={"const": 0}, components={"const": 0},
               regions_complete={"const": True}, regions={"maxItems": 0}),
        _state("compared", first_size=_SIZE, second_size=_SIZE, image_size=_SIZE,
               changed_pixels={"type": "integer", "minimum": 1},
               changed_fraction={"type": "number", "exclusiveMinimum": 0},
               components={"type": "integer", "minimum": 1, "maximum": 128},
               regions_complete={"const": True}, regions={"minItems": 1}),
        _state("component_cap", "reason", first_size=_SIZE, second_size=_SIZE, image_size=_SIZE,
               reason={"const": "too_many_components"}, changed_pixels={"type": "integer", "minimum": 1},
               changed_fraction={"type": "number", "exclusiveMinimum": 0},
               components={"type": "integer", "minimum": 129},
               regions_complete={"const": False}, regions={"maxItems": 0}),
        _state("abstain", "reason", image_size={"type": "null"}, changed_pixels={"type": "null"},
               changed_fraction={"type": "null"}, components={"type": "null"},
               regions_complete={"const": False}, regions={"maxItems": 0}),
    ])


_MAP_REGION = _object({
    "status": _enum("mapped", "abstain"),
    "direction": _enum("query_to_reference", "reference_to_query"),
    "reason": _REASON, "location_reason": _TEXT,
    "coordinate_frame": {"const": "encoded-image-normalized"},
    "source_size": _SIZE, "target_size": _SIZE, "source_bbox": _BBOX,
    "target_quad": _array(_array(_FRACTION, 2), 4), "target_bbox": _BBOX,
    "target_box_pixels": _BOX,
    "inspect_region": _object({"x0": _FRACTION, "y0": _FRACTION, "x1": _FRACTION, "y1": _FRACTION,
                               "coordinate_frame": {"const": "native"}, "frame_index": {"const": 0}}),
    "alignment_residual": _object({"median_residual_reference_working_px": _NUMBER,
                                    "max_residual_reference_working_px": _NUMBER,
                                    "reference_working_size": _SIZE}),
}, ["status", "direction"], oneOf=[
    _state("mapped", "coordinate_frame", "source_size", "target_size", "source_bbox",
           "target_quad", "target_bbox", "target_box_pixels", "inspect_region", "alignment_residual"),
    _state("abstain", "reason"),
])


_RETENTION_EVIDENCE = ["coordinate_frame", "reference_size", "query_size", "reference_bbox",
                       "estimated_status", "estimated_visible_fraction", "visible_query_polygon",
                       "guard_reference_working_px", "guarded_fraction_interval", "alignment_residual"]
_RETENTION = _object({
    "status": _enum("fully_retained", "partial", "outside", "indeterminate"),
    "reason": _REASON, "location_reason": _TEXT,
    "coordinate_frame": {"const": "encoded-image-normalized"},
    "reference_size": _SIZE, "query_size": _SIZE, "reference_bbox": _BBOX,
    "estimated_status": _enum("fully_retained", "partial", "outside"),
    "estimated_visible_fraction": _FRACTION,
    "visible_query_polygon": _array(_array(_FRACTION, 2), maxItems=8),
    "guard_reference_working_px": {"type": "number", "minimum": 1},
    "guarded_fraction_interval": _array(_FRACTION, 2),
    "alignment_residual": _MAP_REGION["properties"]["alignment_residual"],
    "region_pixel_agreement": {"const": "not_measured"},
}, ["status", "region_pixel_agreement"], additionalProperties=False, oneOf=[
    *(_state(status, *_RETENTION_EVIDENCE, estimated_status={"const": status},
             **({"estimated_visible_fraction": {"const": 1}} if status == "fully_retained" else
                {"estimated_visible_fraction": {"const": 0}, "visible_query_polygon": {"maxItems": 0}}
                if status == "outside" else
                {"estimated_visible_fraction": {"type":"number","exclusiveMinimum":0,"exclusiveMaximum":1}}))
      for status in ("fully_retained", "partial", "outside")),
    _state("indeterminate", "reason", *_RETENTION_EVIDENCE,
           reason={"const": "near_alignment_boundary"}),
    _state("indeterminate", "reason", reason={"not": {"const": "near_alignment_boundary"}}),
])


_TEXT_MATCH = _object({
    "line": _COUNT, "status": _enum("located", "unlocated"),
    "bbox": _BBOX,
    "words": _array(_object({"text": _TEXT, "confidence": {"type": ["number", "null"]},
                             "bbox": _BBOX, "quad": _QUAD}, additionalProperties=False), minItems=1, maxItems=MAX_QUERY_WORDS),
    "gap_ratio": {"type": ["number", "null"], "minimum": 0},
    "gap_policy": _enum("within_limit", "exceeds_limit", "not_measured"),
    "reason": _enum("word_link_unavailable", "word_extent_unavailable"),
}, ["line", "status", "gap_ratio"], additionalProperties=False,
    oneOf=[{**_state("located", "bbox", "words"), "not": {"required": ["reason"]}},
           {**_state("unlocated", "reason", gap_ratio={"type": "null"}, gap_policy={"const": "not_measured"}),
            "not": {"anyOf": [{"required": ["bbox"]}, {"required": ["words"]}]}}])
_TEXT_LOCATIONS = _object({
    **{k: v for k, v in _DESCRIPTOR_PROPERTIES.items() if k != "modules"}, "region": _REGION,
    "query": _TEXT, "match_limit": {"type": "integer", "minimum": 1, "maximum": MAX_MATCH_LIMIT},
    "ocr_language": {"type": "string", "minLength": 1, "maxLength": MAX_OCR_LANGUAGE_CHARS,
                     "pattern": "^" + OCR_LANGUAGE_PATTERN + "$"},
    "max_gap_ratio": {"type": ["number", "null"], "minimum": 0, "maximum": MAX_GAP_RATIO},
    "method": {"const": "exact-observed-ocr-tokens"}, "status": _enum("observed", "ocr_unavailable"),
    "matches": _array(_TEXT_MATCH, maxItems=MAX_MATCH_LIMIT), "reason": _REASON,
    "observed_match_count": _COUNT, "matches_truncated": _BOOL, "ocr_word_count": _COUNT,
    "word_boxes_count": _COUNT, "word_boxes_truncated": _BOOL,
    "ocr_confidence": {"type": ["number", "null"]}, "ocr_pass": _TEXT, "numeric_disagreements": _BOOL,
}, ["source", "width", "height", "query", "match_limit", "max_gap_ratio", "method", "status", "matches"],
    additionalProperties=False, oneOf=[
        {**_state("observed", "observed_match_count", "matches_truncated", "ocr_word_count",
                  "word_boxes_count", "word_boxes_truncated", "ocr_confidence", "ocr_pass", "numeric_disagreements"),
         "not": {"required": ["reason"]}},
        {**_state("ocr_unavailable", "reason", matches={"maxItems": 0}),
         "not": {"anyOf": [{"required": [key]} for key in ("observed_match_count", "matches_truncated",
                   "ocr_word_count", "word_boxes_count", "word_boxes_truncated", "ocr_confidence", "ocr_pass",
                   "numeric_disagreements")]}}])


_RUN_EDGE = {"type": "integer", "minimum": 0, "maximum": _MAX_SIDE}
_RUN_INDEX = {"type": "integer", "minimum": 0, "maximum": _MAX_SIDE-1}
_RUN_STRIP = _object({
    "index": _RUN_INDEX, "matched_pixels": _RUN_EDGE, "run_count": _RUN_EDGE,
    "runs_complete": _BOOL, "runs": _array(_array(_RUN_EDGE, 2), maxItems=MAX_RUNS_PER_STRIP),
}, additionalProperties=False, oneOf=[
    {"properties": {"runs_complete": {"const": True},
                    "run_count": {"maximum": MAX_RUNS_PER_STRIP}}},
    {"properties": {"runs_complete": {"const": False},
                    "run_count": {"minimum": MAX_RUNS_PER_STRIP + 1},
                    "runs": {"maxItems": 0}}},
])
_COLOR_RUNS = _object({
    "image_size": {"anyOf": [_SIZE, {"type": "null"}]},
    "coordinate_frame": {"const": "decoded-image-pixel-edges"},
    "color_space": {"const": "decoded-rgb8"}, "alpha_canvas": {"const": "#ffffff"},
    "exif_applied": {"const": False}, "color": {"type": "string", "pattern": "^#[0-9a-f]{6}$"},
    "tolerance": {"type": "integer", "minimum": 0, "maximum": 255},
    "axis": _enum("rows", "columns"),
    "positions": _array(_RUN_INDEX, minItems=1, maxItems=MAX_STRIPS),
    "span": {"anyOf": [_array(_RUN_EDGE, 2), {"type": "null"}]},
    "status": _enum("measured", "abstain"), "reason": _REASON,
    "strips": _array(_RUN_STRIP, maxItems=MAX_STRIPS),
}, ["image_size", "coordinate_frame", "color_space", "alpha_canvas", "exif_applied",
    "color", "tolerance", "axis", "positions", "span", "status", "strips"],
    additionalProperties=False, oneOf=[
        {**_state("measured", image_size=_SIZE, span=_array(_RUN_EDGE, 2), strips={"minItems": 1}),
         "not": {"required": ["reason"]}},
        _state("abstain", "reason", strips={"maxItems": 0}),
    ])


_SEED_POINT = _array(_RUN_INDEX, 2)
_SEED_GROUP_ID = {"type": "integer", "minimum": 1, "maximum": MAX_POINTS}
_SEED = _object({
    "point": _SEED_POINT, "matches_color": _BOOL,
    "group": {"anyOf": [_SEED_GROUP_ID, {"type": "null"}]},
}, additionalProperties=False, oneOf=[
    {"properties": {"matches_color": {"const": True}, "group": _SEED_GROUP_ID}},
    {"properties": {"matches_color": {"const": False}, "group": {"type": "null"}}},
])
_COLOR_CONNECTIVITY = _object({
    "image_size": {"anyOf": [_SIZE, {"type": "null"}]},
    "coordinate_frame": {"const": "decoded-image-pixel-edges"},
    "color_space": {"const": "decoded-rgb8"}, "alpha_canvas": {"const": "#ffffff"},
    "exif_applied": {"const": False}, "connectivity": {"const": 8},
    "color": {"type": "string", "pattern": "^#[0-9a-f]{6}$"},
    "tolerance": {"type": "integer", "minimum": 0, "maximum": 255},
    "points": _array(_SEED_POINT, minItems=1, maxItems=MAX_POINTS),
    "status": _enum("measured", "abstain"), "reason": _REASON,
    "seeds": _array(_SEED, maxItems=MAX_POINTS),
    "groups": _array(_object({
        "group": _SEED_GROUP_ID, "matched_pixels": {"type": "integer", "minimum": 1, "maximum": 4_000_000},
        "box_pixels": _array(_RUN_EDGE, 4),
    }, additionalProperties=False), maxItems=MAX_POINTS),
}, ["image_size", "coordinate_frame", "color_space", "alpha_canvas", "exif_applied", "connectivity",
    "color", "tolerance", "points", "status", "seeds", "groups"], additionalProperties=False,
    oneOf=[
        {**_state("measured", image_size=_SIZE, seeds={"minItems": 1}), "not": {"required": ["reason"]}},
        _state("abstain", "reason", seeds={"maxItems": 0}, groups={"maxItems": 0}),
    ])


_PALETTE_POSITIVE = {"type": "integer", "minimum": 1, "maximum": _MAX_PIXELS}
_PALETTE_COUNT = {"type": ["integer", "null"], "minimum": 0, "maximum": _MAX_PIXELS}
_COLOR_PALETTE = _object({
    "limit": {"type": "integer", "minimum": 1, "maximum": MAX_COLOR_LIMIT},
    "color_space": {"const": "decoded-rgb8"}, "alpha_canvas": {"const": "#ffffff"},
    "coordinate_frame": _enum("decoded-image-pixel-edges", "crop-local-decoded-image-pixel-edges"),
    "exif_applied": {"const": False}, "image_size": {"anyOf": [_SIZE, {"type": "null"}]},
    "region": _object({"original_width": {"type": "integer", "minimum": 1, "maximum": _MAX_SIDE},
                       "original_height": {"type": "integer", "minimum": 1, "maximum": _MAX_SIDE},
                       "box_pixels": _array(_RUN_EDGE, 4)}, additionalProperties=False),
    "status": _enum("measured", "abstain"), "reason": _REASON,
    "colors": _array(_object({"color": {"type": "string", "pattern": "^#[0-9a-f]{6}$"},
                             "pixels": _PALETTE_POSITIVE}, additionalProperties=False), maxItems=MAX_COLOR_LIMIT),
    "measured_pixels": _PALETTE_COUNT, "distinct_colors": _PALETTE_COUNT,
    "colors_complete": _BOOL, "listed_fraction": {"type": ["number", "null"], "minimum": 0, "maximum": 1},
    "omitted_colors": _PALETTE_COUNT, "omitted_pixels": _PALETTE_COUNT,
}, ["limit", "color_space", "alpha_canvas", "coordinate_frame", "exif_applied", "image_size",
    "status", "colors", "measured_pixels", "distinct_colors", "colors_complete",
    "listed_fraction", "omitted_colors", "omitted_pixels"], additionalProperties=False,
    allOf=[{"if": {"properties": {"coordinate_frame": {"const": "crop-local-decoded-image-pixel-edges"}}},
            "then": {"required": ["region"], "properties": {"status": {"const": "measured"}, "image_size": _SIZE}},
            "else": {"not": {"required": ["region"]}}}],
    oneOf=[
        {**_state("measured", image_size=_SIZE, measured_pixels=_PALETTE_POSITIVE,
                  distinct_colors=_PALETTE_POSITIVE, colors={"minItems": 1},
                  colors_complete={"const": True}, listed_fraction={"const": 1},
                  omitted_colors={"const": 0}, omitted_pixels={"const": 0}),
         "not": {"required": ["reason"]}},
        {**_state("measured", image_size=_SIZE, measured_pixels=_PALETTE_POSITIVE,
                  distinct_colors=_PALETTE_POSITIVE, colors={"minItems": 1},
                  colors_complete={"const": False}, listed_fraction={"type": "number", "exclusiveMinimum": 0, "exclusiveMaximum": 1},
                  omitted_colors=_PALETTE_POSITIVE, omitted_pixels=_PALETTE_POSITIVE),
         "not": {"required": ["reason"]}},
        _state("abstain", "reason", colors={"maxItems": 0}, colors_complete={"const": False},
               measured_pixels={"type": "null"}, distinct_colors={"type": "null"},
               listed_fraction={"type": "null"}, omitted_colors={"type": "null"}, omitted_pixels={"type": "null"}),
    ])


OUTPUT_SCHEMAS: dict[str, dict[str, Any]] = {
    "describe_image": _DESCRIPTOR,
    "locate_text": _TEXT_LOCATIONS,
    "locate_text_batch": _object({"results": _array(_TEXT_LOCATIONS, minItems=1, maxItems=MAX_TEXT_BATCH_QUERIES)}, additionalProperties=False),
    "inspect_region": _CROP,
    "locate_image": _LOCATION,
    "compare_images": _CHANGE,
    "compare_pixel_changes": _PIXEL_CHANGES,
    "find_occurrences": _OCCURRENCES,
    "measure_viewport_overlap": _VIEWPORT,
    "measure_color_regions": _COLOR,
    "measure_color_regions_batch": _object({"results": _array(_COLOR, minItems=1, maxItems=_MAX_BATCH_QUERIES)}, additionalProperties=False),
    "measure_color_runs": _COLOR_RUNS,
    "measure_color_connectivity": _COLOR_CONNECTIVITY,
    "measure_color_palette": _COLOR_PALETTE,
    "map_region": _MAP_REGION,
    "measure_region_retention": _RETENTION,
}
