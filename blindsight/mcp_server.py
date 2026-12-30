"""Serve local image measurements over MCP stdio.

Use a descriptor for an overview or select the exact tool for a known
measurement. The server returns text or structured JSON, not inferred
scene meaning. It implements a small JSON-RPC stdio subset directly,
without an additional MCP SDK dependency.

Run with ``python -m blindsight.mcp_server`` or ``blindsight-mcp``.
"""

from __future__ import annotations

from functools import partial

import base64
import binascii
from email.errors import (FirstHeaderLineIsContinuationDefect, InvalidHeaderDefect,
                          MissingHeaderBodySeparatorDefect)
import http.client
import json
import os
import sys
import urllib.request
from typing import Any

from . import __version__
from .tiff_pages import MAX_PAGE_INDEX
from .animation import MAX_FRAME_INDEX, frame_notice
from .context import DEFAULT_OCR_WORD_LIMIT, MAX_OCR_WORD_LIMIT
from .formatter import alpha_notice, color_notice, orientation_notice, page_notice, validate_budget
from .crop_extraction import (SourceError, _generated_path_error, crop_coordinate, validate_crop,
                              extract_resolved)
from .extractor import SelectionError, extract_selected, resolve_modules, validate_ocr_word_limit, validate_ocr_word_extents, validate_frame_index, validate_coordinate_frame, validate_ocr_order, validate_color_mode, validate_page_index, validate_ocr_language, MAX_OCR_LANGUAGE_CHARS, OCR_LANGUAGE_PATTERN, table_text_runner
from .image_relation import locate_image, render_location
from .image_changes import compare_images, render_changes
from .pixel_changes import SAMPLE_MODES, compare_pixel_changes, render_pixel_changes
from .text_locations import (DEFAULT_MATCH_LIMIT, MAX_MATCH_LIMIT, MAX_QUERY_CHARS, MAX_GAP_RATIO,
                             MAX_TEXT_BATCH_QUERIES, MAX_TEXT_BATCH_WORD_SLOTS,
                             validate_text_query, validate_text_queries, project_text_locations,
                             project_text_locations_batch, render_text_locations, render_text_locations_batch)
from .image_occurrences import MATCH_MODES, find_occurrences, render_occurrences
from .viewport_overlap import measure_viewport_overlap, render_viewport_overlap
from .color_regions import (_MAX_SIDE, _MAX_BATCH_QUERIES, measure_color_regions, measure_color_regions_batch,
                            render_color_regions, render_color_regions_batch)
from .color_runs import MAX_STRIPS, run_color_query, render_color_runs
from .color_connectivity import MAX_POINTS, run_connectivity_query, render_color_connectivity
from .color_palette import DEFAULT_COLOR_LIMIT, MAX_COLOR_LIMIT, measure_color_palette, render_color_palette
from .region_mapping import DIRECTIONS, map_region, render_region_mapping
from .region_retention import measure_region_retention, render_region_retention
from .modules import codes, load_registry
from .modules.ocr import ORDER_NOTICE, INSTALL_EXTRA as OCR_INSTALL_EXTRA
from .mcp_schemas import OUTPUT_SCHEMAS

# Only 2025-06-18 supports native structured tool results. Unknown
# protocol requests still negotiate the newest revision we implement.
_PROTOCOL_VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")
_STRUCTURED_PROTOCOL = "2025-06-18"
_JSON_ONLY = os.environ.get("BLINDSIGHT_MCP_JSON_ONLY", "").strip().lower() in ("1", "true", "yes", "on")

_MAX_DOWNLOAD = 30 * 1024 * 1024  # refuse image downloads larger than this
# Allow the base64 expansion plus framing overhead. Drain overlong lines
# in bounded chunks so the next request can still be served.
_MAX_FRAME = 4 * ((_MAX_DOWNLOAD + 2) // 3) + 1024 * 1024
_FETCH_TIMEOUT = 30               # seconds

# Plugins run arbitrary third-party code, so — like the CLI's
# --enable-plugins — they are opt-in, here via an env var set before the
# server starts (there's no argv the MCP client lets you pass through).
_ENABLE_PLUGINS = os.environ.get("BLINDSIGHT_ENABLE_PLUGINS", "").strip().lower() in (
    "1", "true", "yes", "on")
_REGISTRY = load_registry(enable_plugins=_ENABLE_PLUGINS)
_MODULE_NAMES = [m.NAME for m in _REGISTRY]

_SOURCE_DESC = (
    "The image: a local file path, an http(s) URL, a base64 data: URI "
    "(data:image/png;base64,...), or a bare base64-encoded image."
)

_FRAME_PROP = {"type": "integer", "minimum": 0, "maximum": MAX_FRAME_INDEX, "default": 0,
               "description": "Decoder frame index; later GIF/WebP/AVIF and strict APNG. APNG index 0 may be a fallback image."}

_PAGE_PROP = {"type": "integer", "minimum": 0, "maximum": MAX_PAGE_INDEX,
              "description": "Explicit zero-based classic TIFF main-directory index; use same page for crop. Native decoded only."}

_COORDINATE_PROP = {"type": "string", "enum": ["native", "display"], "default": "native",
                    "description": "Use decoder pixels (native), or apply EXIF for still JPEG/PNG/single-page classic TIFF. Use the same choice for overview and crop."}

_COLOR_MODE_PROP = {"type": "string", "enum": ["decoded", "icc-srgb"], "default": "decoded",
                    "description": "Decoded colors, or explicitly convert a supported embedded RGB/gray matrix ICC to 8-bit sRGB. Use the same choice for overview and crop."}

_OCR_ORDER_PROP = {"type": "string", "enum": ["spatial", "engine"], "default": "spatial",
                   "description": "Existing spatial OCR order, or original Tesseract sequence and groups (not verified human order)."}

_BUDGET_PROP = {"type": "integer", "minimum": 1, "description": "Optional text-only character budget; complete sections omitted explicitly."}
_FORMAT_PROP = {"type": "string", "enum": ["text", "json"], "description": "Default text; JSON preserves all selected evidence."}
_OCR_LANGUAGE_PROP = {"type": "string", "minLength": 1, "maxLength": MAX_OCR_LANGUAGE_CHARS,
                      "pattern": "^" + OCR_LANGUAGE_PATTERN + "$",
                      "description": "Optional ordered locally installed text language codes, e.g. hin or eng+tel. Known-text only; no download."}

_COLOR_QUERY_PROPS = {
    "color": {"type": "string", "pattern": "^#[0-9a-fA-F]{6}$"},
    "tolerance": {"type": "integer", "minimum": 0, "maximum": 255, "default": 0},
    "min_pixels": {"type": "integer", "minimum": 1, "maximum": 4000000, "default": 1},
    "crop": {"type": "array", "items": {"type": "number", "minimum": 0, "maximum": 1},
             "minItems": 4, "maxItems": 4,
             "description": "Native normalized edges [x0,y0,x1,y1]; original source caps apply."},
}


_OCR_WORD_LIMIT_PROP = {"type": "integer", "minimum": DEFAULT_OCR_WORD_LIMIT,
                        "maximum": MAX_OCR_WORD_LIMIT, "default": DEFAULT_OCR_WORD_LIMIT,
                        "description": "Maximum OCR word centers and optional extents; line text unaffected."}

# Fractions of image width/height, so callers never need pixel dimensions.
_REGION_PROPS = {
    "x0": {"type": "number", "minimum": 0, "maximum": 1,
           "description": "Left edge of the region, 0.0-1.0."},
    "y0": {"type": "number", "minimum": 0, "maximum": 1,
           "description": "Top edge of the region, 0.0-1.0."},
    "x1": {"type": "number", "minimum": 0, "maximum": 1,
           "description": "Right edge of the region, 0.0-1.0."},
    "y1": {"type": "number", "minimum": 0, "maximum": 1,
           "description": "Bottom edge of the region, 0.0-1.0."},
}

_TOOLS: list[dict[str, Any]] = [
    {
        "name": "describe_image",
        "description": (
            "Extract a factual text descriptor from an image using classical "
            "image processing (no vision model): resolution, OCR text with "
            "layout, ruled tables as rows of cells, colours, region "
            "geometry, shapes, face counts, QR/barcode values, EXIF. Use for "
            "an overview or select only the modules you need. For known text "
            "or exact pixel facts, use the dedicated measurement tools instead. "
            "If text is uncertain or detail is small, try inspect_region. "
            "The descriptor does not establish identity, mood or scene meaning."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "source": {"type": "string", "description": _SOURCE_DESC},
                "frame_index": _FRAME_PROP,
                "page_index": _PAGE_PROP,
                "coordinate_frame": _COORDINATE_PROP,
                "color_mode": _COLOR_MODE_PROP,
                "ocr_order": _OCR_ORDER_PROP,
                "codes_backend": {
                    "type": "string", "enum": list(codes.BACKENDS), "default": "opencv",
                    "description": f"Reader for codes. zxing requires the {codes.INSTALL_EXTRA}.",
                },
                "modules": {
                    "minItems": 1,
                    "type": "array",
                    "items": {"type": "string", "enum": _MODULE_NAMES},
                    "description": ("Optional subset of modules to run "
                                    "(diagram, containment, scoped_diagram, page_outline, control_marks and indexed_color require explicit selection)."),
                },
                "ocr_word_limit": _OCR_WORD_LIMIT_PROP,
                "table_text": {"type": "boolean", "default": True,
                               "description": "False skips only table cell text; requires tables module. Other OCR may still run."},
                "ocr_word_extents": {"type": "boolean", "default": False,
                                     "description": "Include measured OCR word bounds and native confidence."},
                "format": _FORMAT_PROP,
                "max_chars": _BUDGET_PROP,
            },
            "required": ["source"],
        },
        "annotations": {"readOnlyHint": True},
    },
    {
        "name": "read_text",
        "description": (
            "Deep-read a text-heavy image (receipt, invoice, document scan, "
            "screenshot, slide): OCR text with line and paragraph breaks, "
            "plus any ruled tables reconstructed cell by cell. "
            "Use ocr_order=engine to preserve the original Tesseract sequence, not verified human order. "
            "Handles tilted scans and light-on-dark text. Use this instead "
            "of describe_image when you only care about what the image says. "
            "Set include_positions=true to get each line's bounding box for "
            "follow-up inspect_region calls."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "source": {"type": "string", "description": _SOURCE_DESC},
                "frame_index": _FRAME_PROP,
                "page_index": _PAGE_PROP,
                "coordinate_frame": _COORDINATE_PROP,
                "color_mode": _COLOR_MODE_PROP,
                "ocr_order": _OCR_ORDER_PROP,
                "include_positions": {
                    "type": "boolean",
                    "description": ("Also list each text line's relative "
                                    "bounding box (default false)."),
                },
            },
            "required": ["source"],
        },
        "annotations": {"readOnlyHint": True},
    },
    {
        "name": "locate_text",
        "description": ("Locate exact case- and punctuation-sensitive observed OCR words within one engine line. "
                        "Whitespace is normalized. Returns only requested candidates with measured word geometry, "
                        "not confirmed authored phrases, UI elements or absence. Repeated/unlocated results are explicit. "
                        "Optional max_gap_ratio reports a horizontal spacing policy, never hides candidates."),
        "inputSchema": {
            "type": "object",
            "properties": {
                "source": {"type": "string", "description": _SOURCE_DESC},
                "query": {"type": "string", "minLength": 1, "maxLength": MAX_QUERY_CHARS},
                "match_limit": {"type": "integer", "minimum": 1, "maximum": MAX_MATCH_LIMIT, "default": DEFAULT_MATCH_LIMIT},
                "max_gap_ratio": {"type": "number", "minimum": 0, "maximum": MAX_GAP_RATIO,
                                  "description": "Optional maximum horizontal gap divided by larger adjacent glyph height; reports policy only."},
                "crop": {"type": "array", "items": {"type": "number", "minimum": 0, "maximum": 1}, "minItems": 4, "maxItems": 4},
                "frame_index": _FRAME_PROP,
                "page_index": _PAGE_PROP,
                "coordinate_frame": _COORDINATE_PROP,
                "color_mode": _COLOR_MODE_PROP,
                "ocr_language": _OCR_LANGUAGE_PROP,
                "format": _FORMAT_PROP,
            },
            "required": ["source", "query"], "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True},
    },
    {
        "name": "locate_text_batch",
        "description": ("Locate 1–8 ordered literal OCR queries from one existing extraction. Returns each "
                        "locate_text result unchanged, including repeats, unlocated and unavailable evidence. "
                        f"At most {MAX_TEXT_BATCH_WORD_SLOTS} requested word slots (total query tokens × match_limit). "
                        "No cross-call cache or semantic inference."),
        "inputSchema": {
            "type": "object",
            "properties": {
                "source": {"type": "string", "description": _SOURCE_DESC},
                "queries": {"type": "array", "minItems": 1, "maxItems": MAX_TEXT_BATCH_QUERIES,
                            "items": {"type": "string", "minLength": 1, "maxLength": MAX_QUERY_CHARS}},
                "match_limit": {"type": "integer", "minimum": 1, "maximum": MAX_MATCH_LIMIT, "default": DEFAULT_MATCH_LIMIT},
                "max_gap_ratio": {"type": "number", "minimum": 0, "maximum": MAX_GAP_RATIO,
                                  "description": "Optional shared horizontal gap policy; reports, never filters."},
                "crop": {"type": "array", "items": {"type": "number", "minimum": 0, "maximum": 1}, "minItems": 4, "maxItems": 4},
                "frame_index": _FRAME_PROP,
                "page_index": _PAGE_PROP,
                "coordinate_frame": _COORDINATE_PROP,
                "color_mode": _COLOR_MODE_PROP,
                "ocr_language": _OCR_LANGUAGE_PROP,
                "format": _FORMAT_PROP,
            },
            "required": ["source", "queries"], "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True},
    },
    {
        "name": "inspect_region",
        "description": (
            "Zoom into one region of the image and re-run extraction on just "
            "that crop, from full original resolution (the usual working-size cap still applies). Use it when the "
            "overview descriptor flags something worth a closer look: "
            "low-confidence OCR, a small region, an unreadable code. "
            "Coordinates are fractions of the analyzed source raster (0,0 is top-left; the "
            "whole image is 0,0,1,1), matching the positions the other tools "
            "report for the original. Returned geometry is crop-local; JSON includes the exact pixel box and original dimensions for mapping."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "source": {"type": "string", "description": _SOURCE_DESC},
                "frame_index": _FRAME_PROP,
                "page_index": _PAGE_PROP,
                "coordinate_frame": _COORDINATE_PROP,
                "color_mode": _COLOR_MODE_PROP,
                "ocr_order": _OCR_ORDER_PROP,
                **_REGION_PROPS,
                "ocr_word_limit": _OCR_WORD_LIMIT_PROP,
                "table_text": {"type": "boolean", "default": True,
                               "description": "False skips only table cell text; requires tables module. Other OCR may still run."},
                "ocr_word_extents": {"type": "boolean", "default": False,
                                     "description": "Include measured OCR word bounds and native confidence."},
                "format": _FORMAT_PROP,
                "max_chars": _BUDGET_PROP,
                "codes_backend": {
                    "type": "string", "enum": list(codes.BACKENDS), "default": "opencv",
                    "description": f"Reader for codes. zxing requires the {codes.INSTALL_EXTRA}.",
                },
                "modules": {
                    "minItems": 1,
                    "type": "array",
                    "items": {"type": "string", "enum": _MODULE_NAMES},
                    "description": ("Optional subset of modules to run on "
                                    "the crop (diagram, containment, scoped_diagram, page_outline, control_marks and indexed_color require explicit selection)."),
                },
            },
            "required": ["source", "x0", "y0", "x1", "y1"],
        },
        "annotations": {"readOnlyHint": True},
    },
    {
        "name": "capabilities",
        "description": (
            "Report which extraction modules are available in this "
            "installation (OCR needs the Tesseract binary) and how the tools "
            "are meant to be combined. Call once per session if a module "
            "keeps coming back unavailable."
        ),
        "inputSchema": {"type": "object", "properties": {}},
        "annotations": {"readOnlyHint": True},
    },
    {
        "name": "locate_image",
        "description": (
            "Explicitly compare two local image files. Locate a textured whole "
            "query inside a reference under crop, uniform scale, rotation and "
            "translation, with measured feature and pixel agreement. Reports "
            "normalized coordinates or abstains; not person/object identity, "
            "source attribution or proof of unique origin."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Local query image path."},
                "reference": {"type": "string", "description": "Local reference image path."},
                "format": _FORMAT_PROP,
            },
            "required": ["query", "reference"],
        },
        "annotations": {"readOnlyHint": True},
    },
    {
        "name": "compare_images",
        "description": (
            "Compare two existing local image files using a conservative "
            "bounded image alignment. Report salient measured local appearance "
            "differences, their normalized query bounds and reference corners, "
            "or abstain. No detected regions is not proof of equality. Not "
            "fraud, authenticity, provenance, identity or semantic detection."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Local query image path."},
                "reference": {"type": "string", "description": "Local reference image path."},
                "format": _FORMAT_PROP,
            },
            "required": ["query", "reference"],
        },
        "annotations": {"readOnlyHint": True},
    },
    {
        "name": "compare_pixel_changes",
        "description": (
            "Count exact decoded RGB8 pixel changes (or explicit gray16 unsigned grayscale PNG16 samples) at matching native coordinates "
            "in two equal-size local opaque still rasters. Caller must already know "
            "the coordinates correspond. Optional same normalized crop; boxes are crop-local. "
            "Optional RGB8 channel_tolerance 0–254 counts any channel difference greater than it. "
            "Explicit RGB8 PNG/JPEG crops allow up to 9M original and 4M measured pixels; full decode. "
            "No alignment, resize, alpha canvas, perceptual or semantic equality."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "first": {"type": "string", "description": "Existing local first image path."},
                "second": {"type": "string", "description": "Existing local second image path."},
                "crop": _COLOR_QUERY_PROPS["crop"],
                "sample_mode": {"type": "string", "enum": list(SAMPLE_MODES), "default": "rgb8"},
                "channel_tolerance": {"type": "integer", "minimum": 0, "maximum": 254,
                                      "description": "RGB8 only; count any channel difference greater than this integer."},
                "format": _FORMAT_PROP,
            },
            "required": ["first", "second"],
            "additionalProperties": False,
            "allOf": [{"if": {"required": ["sample_mode"], "properties": {"sample_mode": {"const": "gray16"}}},
                       "then": {"not": {"required": ["channel_tolerance"]}}}],
        },
        "annotations": {"readOnlyHint": True},
    },
    {
        "name": "find_occurrences",
        "description": (
            "Find distinct same-scale local raster patches in a reference, using "
            "full RGB pixel evidence. Existing local opaque still images only. "
            "May miss changed or occluded patches; overlap and caps abstain. "
            "Not semantic object counting or proof of absence in appearance mode. "
            "Use match_mode=exact for literal native opaque RGB8 PNG/JPEG windows "
            "with complete counts or explicit incomplete lower bounds."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Local query image path."},
                "reference": {"type": "string", "description": "Local reference image path."},
                "match_mode": {"type": "string", "enum": list(MATCH_MODES), "default": "appearance"},
                "format": _FORMAT_PROP,
            },
            "required": ["query", "reference"],
        },
        "annotations": {"readOnlyHint": True},
    },
    {
        "name": "measure_viewport_overlap",
        "description": (
            "Measure a signed integer vertical translation between equal-size "
            "local viewport images using moving RGB tile witnesses, or abstain. "
            "Positive means matching content is higher in the second image. "
            "Identity of decoded rasters establishes no displacement. "
            "Not proof of actual scroll, page identity, or complete equality; "
            "no screenshot stitching."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "first": {"type": "string", "description": "Local first viewport image path."},
                "second": {"type": "string", "description": "Local second viewport image path."},
                "format": _FORMAT_PROP,
            },
            "required": ["first", "second"],
        },
        "annotations": {"readOnlyHint": True},
    },
    {
        "name": "measure_color_regions",
        "description": (
            "Count decoded native RGB8 pixels matching a supplied color and "
            "list their 8-connected regions. Local still PNG/JPEG/GIF/WebP. "
            "White canvas for alpha; inclusive maximum channel tolerance. "
            "Optional normalized native crop; returned geometry is crop-local. Native RGB8 PNG/JPEG "
            "crops can use originals up to 9M pixels (crop up to 4M). "
            "Component cap withholds all boxes but keeps exact counts. "
            "Not semantic object counts, geographic areas or chart values."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "source": {"type": "string", "description": "Existing local image path."},
                **_COLOR_QUERY_PROPS,
                "format": _FORMAT_PROP,
            },
            "required": ["source", "color"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True},
    },
    {
        "name": "measure_color_regions_batch",
        "description": (
            "Measure 1–8 explicit native color queries from one local still raster decode. "
            "The ordered results use the same fields as measure_color_regions. Eligible larger PNG/JPEG "
            "originals require every query to have an explicit crop; aggregate 8M measured pixels. No cache or partial "
            "result on a validation or processing error. Not semantic object counts."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "source": {"type": "string", "description": "Existing local image path."},
                "queries": {
                    "type": "array", "minItems": 1, "maxItems": _MAX_BATCH_QUERIES,
                    "items": {
                        "type": "object",
                        "properties": _COLOR_QUERY_PROPS,
                        "required": ["color"],
                        "additionalProperties": False,
                    },
                },
                "format": _FORMAT_PROP,
            },
            "required": ["source", "queries"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True},
    },
    {
        "name": "measure_color_runs",
        "description": (
            "Measure a supplied color along 1–32 ordered native pixel rows or columns "
            "of a local still raster. Optional half-open span and inclusive per-channel "
            "tolerance (default exact). Reports matching counts and half-open runs; "
            "more than 128 runs on a strip withholds its intervals, not its counts. "
            "No interpolation, chart interpretation or object recognition."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "source": {"type": "string", "description": "Existing local image path."},
                "color": _COLOR_QUERY_PROPS["color"],
                "tolerance": _COLOR_QUERY_PROPS["tolerance"],
                "axis": {"enum": ["rows", "columns"], "description": "Rows scan x; columns scan y."},
                "positions": {"type": "array", "minItems": 1, "maxItems": MAX_STRIPS,
                              "items": {"type": "integer", "minimum": 0, "maximum": _MAX_SIDE-1}},
                "span": {"type": "array", "minItems": 2, "maxItems": 2,
                         "items": {"type": "integer", "minimum": 0, "maximum": _MAX_SIDE},
                         "description": "Half-open native start/end. Omit for full strips."},
                "format": _FORMAT_PROP,
            },
            "required": ["source", "color", "axis", "positions"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True},
    },
    {
        "name": "measure_color_connectivity",
        "description": (
            "Group 1–32 caller-selected native [x,y] pixel indices by eight-neighbor "
            "matching decoded RGB8 color across one local still image. Returns only "
            "selected matching components and their exact counts and half-open boxes; "
            "nonmatching points have no group. Local group IDs follow first matching "
            "seed order. No path, semantic object or physical connection is inferred."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "source": {"type": "string", "description": "Existing local image path."},
                "color": _COLOR_QUERY_PROPS["color"],
                "tolerance": _COLOR_QUERY_PROPS["tolerance"],
                "points": {"type": "array", "minItems": 1, "maxItems": MAX_POINTS,
                           "items": {"type": "array", "minItems": 2, "maxItems": 2,
                                     "items": {"type": "integer", "minimum": 0, "maximum": _MAX_SIDE-1}},
                           "description": "Ordered native [x,y] indices, including duplicates."},
                "format": _FORMAT_PROP,
            },
            "required": ["source", "color", "points"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True},
    },
    {
        "name": "measure_color_palette",
        "description": (
            "List the most frequent actual decoded RGB8 colors and exact counts in a "
            "local still image or explicit normalized native crop. Limit 1–64 colors, "
            "default 16; ties by ascending RGB. Native RGB8 PNG/JPEG crops can use originals "
            "up to 9M pixels (crop up to 4M). Reports full distinct color count and "
            "omitted color/pixel counts. No quantization, inferred background, "
            "perceptual labels or semantic color meaning."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "source": {"type": "string", "description": "Existing local image path."},
                "limit": {"type": "integer", "minimum": 1, "maximum": MAX_COLOR_LIMIT, "default": DEFAULT_COLOR_LIMIT},
                "crop": _COLOR_QUERY_PROPS["crop"],
                "format": _FORMAT_PROP,
            },
            "required": ["source"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True},
    },
    {
        "name": "map_region",
        "description": (
            "Map one supplied normalized rectangle using existing locate_image or successful "
            "compare_images JSON, without reading an image. Optionally supply native inspect_region "
            "crop metadata for crop-local input. Returns an estimated target polygon and enclosing "
            "pixel crop arguments; add the same target file to inspect_region. Not an exact rotated "
            "mask, unique placement or error bound. Abstains outside supported image coordinates."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "location": {"type": "object", "description": "Existing location or successful comparison JSON."},
                "region": {"type": "array", "minItems": 4, "maxItems": 4,
                           "items": {"type": "number", "minimum": 0, "maximum": 1},
                           "description": "Normalized source edges [x0,y0,x1,y1], crop-local if crop supplied."},
                "direction": {"type": "string", "enum": list(DIRECTIONS), "default": DIRECTIONS[0]},
                "crop": {"type": "object", "description": "Optional native inspect_region JSON or its region metadata."},
                "format": _FORMAT_PROP,
            },
            "required": ["location", "region"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True},
    },
    {
        "name": "measure_region_retention",
        "description": (
            "Estimate how much of a supplied reference (master) rectangle lies inside the located query "
            "(derivative), using existing locate_image or successful compare_images JSON. No image I/O. "
            "Reports full/partial/outside/indeterminate geometry and a boundary sensitivity guard, "
            "not pixel agreement, provenance or an alignment error bound."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "location": {"type": "object", "description": "Existing location or successful comparison JSON."},
                "region": {"type": "array", "minItems": 4, "maxItems": 4,
                           "items": {"type": "number", "minimum": 0, "maximum": 1},
                           "description": "Reference normalized edges [x0,y0,x1,y1], crop-local if crop supplied."},
                "crop": {"type": "object", "description": "Optional native reference inspect_region JSON or region metadata."},
                "format": _FORMAT_PROP,
            },
            "required": ["location", "region"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True},
    },
]


# ---------------------------------------------------------------------------
# Image source handling


def _declared_length(headers, url: str) -> int | None:
    # HTTP permits normalizing identical repeated decimal lengths. Never
    # interpret signed, empty, conflicting or unbounded integer fields.
    declared = None
    for header in headers.get_all("Content-Length", []):
        for part in header.split(","):
            value = part.strip(" \t")
            if not value or not value.isascii() or not value.isdecimal():
                raise SourceError("invalid Content-Length in HTTP image response")
            canonical = value.lstrip("0") or "0"
            if declared is not None and declared != canonical:
                raise SourceError("conflicting Content-Length values in HTTP image response")
            declared = canonical
    if declared is None:
        return None
    cap = str(_MAX_DOWNLOAD)
    if len(declared) > len(cap) or (len(declared) == len(cap) and declared > cap):
        raise SourceError(f"image at {url} exceeds {_MAX_DOWNLOAD} bytes")
    return int(declared)


def _fetch_url(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "blindsight-mcp"})
    with urllib.request.urlopen(request, timeout=_FETCH_TIMEOUT) as resp:
        # HTTPMessage uses the email parser. A structurally broken header can
        # hide declared framing from get_all(); MIME-body defects alone are
        # irrelevant to this header-only parser.
        if any(isinstance(defect, (FirstHeaderLineIsContinuationDefect,
                                   InvalidHeaderDefect, MissingHeaderBodySeparatorDefect))
               for defect in resp.headers.defects):
            raise SourceError("malformed HTTP image response headers")
        length = _declared_length(resp.headers, url)
        transfer = [part.strip().lower()
                    for header in resp.headers.get_all("Transfer-Encoding", [])
                    for part in header.split(",")]
        if transfer and length is not None:
            raise SourceError("ambiguous HTTP image response: both Transfer-Encoding and Content-Length")
        if transfer and (transfer != ["chunked"] or not resp.chunked):
            raise SourceError("unsupported HTTP image transfer encoding")
        try:
            # Read a normalized declared length explicitly: urllib may not
            # recognize a comma-combined length and might otherwise wait for
            # connection closure. Unknown-length reads remain capped.
            data = resp.read(length if length is not None else _MAX_DOWNLOAD + 1)
        except http.client.IncompleteRead as exc:
            raise SourceError("incomplete HTTP image response") from exc
        if len(data) > _MAX_DOWNLOAD:
            raise SourceError(f"image at {url} exceeds {_MAX_DOWNLOAD} bytes")
        if length is not None and len(data) != length:
            raise SourceError(f"incomplete HTTP image response: declared {length} bytes, received {len(data)}")
        return data


def _decode_base64(payload: str) -> bytes:
    if len(payload) > 4 * ((_MAX_DOWNLOAD + 2) // 3):
        raise SourceError("inline image exceeds byte limit")
    try:
        data = base64.b64decode(payload, validate=True)
        if len(data) > _MAX_DOWNLOAD:
            raise SourceError("inline image exceeds byte limit")
        return data
    except (binascii.Error, ValueError) as exc:
        raise SourceError(f"invalid base64 image data: {exc}") from exc


def _mime_token(value: str) -> bool:
    # Intersection of MIME tokens and RFC 2397's URL characters.
    # Escaped octets stay opaque; no percent-decoding of metadata.
    if not value:
        return False
    i = 0
    while i < len(value):
        char = value[i]
        if char == "%":
            escaped = value[i + 1:i + 3]
            if len(escaped) != 2 or any(c not in "0123456789abcdefABCDEF" for c in escaped):
                return False
            i += 3
        elif char.isascii() and (char.isalnum() or char in "-_.!~*'&+$"):
            i += 1
        else:
            return False
    return True


def _data_uri_payload(source: str) -> bytes:
    head, separator, payload = source.partition(",")
    if not separator:
        raise SourceError("malformed data: URI (no comma)")
    fields = head[5:].split(";")
    if len(fields) < 2 or fields[-1].lower() != "base64":
        raise SourceError("data: URI requires a terminal ;base64 marker")
    # An omitted media type is legal; actual format detection remains the
    # image decoder's job. Allow MIME parameters with URL-escaped tokens,
    # not a second bare base64 marker or malformed parameter.
    if fields[0]:
        media = fields[0].split("/")
        if len(media) != 2 or not all(_mime_token(part) for part in media):
            raise SourceError("malformed data: URI media type")
    for parameter in fields[1:-1]:
        key, equals, value = parameter.partition("=")
        if not equals or not _mime_token(key) or not _mime_token(value):
            raise SourceError("malformed data: URI media parameter")
    return _decode_base64(payload.strip())


def _source_bytes(source: str) -> tuple[bytes | None, str]:
    """Resolve a source argument to (raw bytes, display label).

    ``None`` bytes means the source is already a local path and can be read in place. Everything else — URL, data URI, bare base64 — is materialised to bytes for a temp file.
    """
    if not isinstance(source, str):
        raise SourceError("source must be a string")
    if source.startswith("data:"):
        return _data_uri_payload(source), "<data URI>"
    if source.startswith(("http://", "https://")):
        return _fetch_url(source), source
    if os.path.exists(source):
        return None, source
    # Not a path, not a URL: last interpretation is bare base64. Whitespace
    # is stripped because clients often wrap long payloads.
    compact = "".join(source.split())
    if len(compact) > 64:
        return _decode_base64(compact), "<base64 image>"
    raise SourceError(
        f"image not found: {source!r} is not an existing file, a URL, "
        "a data: URI, or valid base64")


def _extract_from_source(source: str, modules: list[str] | None = None,
                         codes_backend: str = "opencv",
                         crop: tuple[float, float, float, float] | None = None, *,
                         ocr_word_limit: int = DEFAULT_OCR_WORD_LIMIT,
                         ocr_word_extents: bool = False, frame_index: int = 0,
                         coordinate_frame: str = "native", ocr_order: str = "spatial", color_mode: str = "decoded",
                         page_index: int | None = None, _runner=None, table_text: bool = True):
    """Load a source, optionally crop it, and run extraction.

    Returns the descriptor with ``source`` rewritten to the display label instead of the server-created temporary filename.
    """
    validate_ocr_word_limit(ocr_word_limit)
    validate_ocr_word_extents(ocr_word_extents)
    validate_ocr_order(ocr_order)
    validate_frame_index(frame_index)
    validate_coordinate_frame(coordinate_frame, frame_index)
    validate_color_mode(color_mode, frame_index)
    validate_page_index(page_index, frame_index, coordinate_frame, color_mode)
    selected = resolve_modules(_REGISTRY, modules, codes_backend)
    if crop is not None:
        crop = validate_crop(crop)
    runner = table_text_runner(extract_selected if _runner is None else _runner, selected, table_text)
    data, label = _source_bytes(source)
    return extract_resolved(source, label, selected, codes_backend, runner,
                            data=data, crop=crop, ocr_word_limit=ocr_word_limit,
                            ocr_word_extents=ocr_word_extents, frame_index=frame_index,
                            coordinate_frame=coordinate_frame, ocr_order=ocr_order,
                            color_mode=color_mode, page_index=page_index)


# ---------------------------------------------------------------------------
# Tool implementations (each returns the text the model will read)


def _output_options(args):
    fmt = args.get("format", "text")
    budget = args.get("max_chars")
    if fmt not in ("text", "json"):
        raise SourceError("format must be text or json")
    try:
        validate_budget(budget)
    except ValueError as exc:
        raise SourceError(str(exc)) from exc
    if fmt == "json" and budget is not None:
        raise SourceError("max_chars is text-only")


def _render_descriptor(descriptor, args, *, native=False):
    if args.get("format", "text") == "json":
        data = descriptor.to_json()
        return data if native else json.dumps(data, indent=2)
    try:
        return descriptor.to_text(max_chars=args.get("max_chars"))
    except ValueError as exc:
        raise SourceError(str(exc)) from exc


def _page_option(args):
    if "page_index" in args and args["page_index"] is None:
        raise SelectionError("page_index must be an integer")
    return args.get("page_index")


def _tool_describe_image(args: dict[str, Any], *, native=False) -> str | dict:
    _output_options(args)
    descriptor = _extract_from_source(args["source"], modules=args.get("modules"),
                                      codes_backend=args.get("codes_backend", "opencv"),
                                      ocr_word_limit=args.get("ocr_word_limit", DEFAULT_OCR_WORD_LIMIT),
                                      ocr_word_extents=args.get("ocr_word_extents", False),
                                      frame_index=args.get("frame_index", 0),
                                      coordinate_frame=args.get("coordinate_frame", "native"),
                                      ocr_order=args.get("ocr_order", "spatial"),
                                      color_mode=args.get("color_mode", "decoded"),
                                      page_index=_page_option(args), table_text=args.get("table_text", True))
    return _render_descriptor(descriptor, args, native=native)


def _tool_read_text(args: dict[str, Any]) -> str:
    descriptor = _extract_from_source(args["source"],
                                      modules=["ocr", "tables"], frame_index=args.get("frame_index", 0),
                                      coordinate_frame=args.get("coordinate_frame", "native"),
                                      ocr_order=args.get("ocr_order", "spatial"),
                                      color_mode=args.get("color_mode", "decoded"),
                                      page_index=_page_option(args))
    ocr = descriptor.get("ocr")
    tables = descriptor.get("tables")

    lines: list[str] = [f"source: {descriptor.source}",
                        f"size: {descriptor.width}x{descriptor.height}", ""]
    if descriptor.source_orientation is not None:
        lines.insert(2, orientation_notice(descriptor.source_orientation))
    if descriptor.source_page is not None:
        lines.insert(2, page_notice(descriptor.source_page))
        if descriptor.image_view is not None:
            lines.insert(3, alpha_notice(descriptor.image_view))
    if descriptor.source_frame is not None:
        lines.insert(2, frame_notice(descriptor.source_frame))
        if descriptor.image_view is not None:
            lines.insert(3, alpha_notice(descriptor.image_view))
    elif descriptor.source_page is None and descriptor.image_view is not None:
        # Ordinary native stills use the same white matte as selected views.
        # Keep existing orientation/ICC notice ordering and avoid page duplicates.
        position = 3 if descriptor.source_orientation is not None or descriptor.color_view is not None else 2
        lines.insert(position, alpha_notice(descriptor.image_view))
    if descriptor.color_view is not None:
        lines.insert(2, color_notice(descriptor.color_view))

    if ocr is not None and ocr.available and "reading_order" in ocr.data:
        lines.append(ORDER_NOTICE)

    if ocr is None or not ocr.available:
        note = ocr.note if ocr is not None else "module missing"
        lines.append(f"OCR unavailable: {note}")
    elif ocr.data["word_count"] == 0:
        lines.append("No text detected.")
    else:
        conf = ocr.data["confidence"]
        reliability = "reliable" if conf >= 75 and not ocr.data.get("numeric_disagreements") else "uncertain"
        recovered = ocr.data.get("pass")
        suffix = (f", recovered via {recovered} pass"
                  if recovered not in (None, "original", "binarized") else "")
        lines.append(f"confidence: {conf}% ({reliability}{suffix})")
        if ocr.data.get("numeric_disagreements"):
            lines.append("numeric_disagreements: verify digits against image; OCR passes disagree")
        lines.append("")
        for para in ocr.data["paragraphs"]:
            lines.extend(para)
            lines.append("")

    if tables is not None and tables.available and tables.data["count"]:
        lines.append("--- tables (cells in reading order) ---")
        lines.extend(tables.render(tables.data))
        lines.append("")

    if (ocr is not None and ocr.available and ocr.data["word_count"]
            and args.get("include_positions")):
        lines.append("--- line positions (fractions of image) ---")
        # line_boxes already contain three-decimal fractions. Preserve them
        # so the text positions can be passed to inspect_region unchanged.
        for box in ocr.data["line_boxes"]:
            lines.append(
                f'({box["x0"]:.3f},{box["y0"]:.3f})-'
                f'({box["x1"]:.3f},{box["y1"]:.3f}) "{box["text"]}"')

    while lines and not lines[-1]:
        lines.pop()
    return "\n".join(lines)


def _text_location_language(args: dict[str, Any]) -> str | None:
    if "ocr_language" in args and args["ocr_language"] is None:
        raise SelectionError("ocr_language must be a language choice when supplied")
    return validate_ocr_language(args.get("ocr_language"))


def _text_location_descriptor(args: dict[str, Any], language: str | None = None):
    crop = validate_crop(args["crop"]) if "crop" in args else None
    runner = {} if language is None else {"_runner": partial(extract_selected, ocr_language=language)}
    return _extract_from_source(args["source"], modules=["ocr"], crop=crop,
                                ocr_word_limit=MAX_OCR_WORD_LIMIT, ocr_word_extents=True,
                                ocr_order="engine", frame_index=args.get("frame_index", 0),
                                coordinate_frame=args.get("coordinate_frame", "native"),
                                color_mode=args.get("color_mode", "decoded"), page_index=_page_option(args), **runner)


def _tool_locate_text(args: dict[str, Any], *, native=False) -> str | dict:
    if set(args) - {"source", "query", "match_limit", "max_gap_ratio", "crop", "frame_index",
                    "page_index", "coordinate_frame", "color_mode", "ocr_language", "format"}:
        raise SourceError("locate_text accepts only query, source, match_limit, max_gap_ratio, crop, image selectors, ocr_language and format")
    _output_options(args)
    limit = args.get("match_limit", DEFAULT_MATCH_LIMIT)
    gap = args.get("max_gap_ratio")
    if "max_gap_ratio" in args and gap is None:
        raise SourceError("max_gap_ratio must be a number when supplied")
    tokens = validate_text_query(args["query"], limit, gap)
    language = _text_location_language(args)
    descriptor = _text_location_descriptor(args, language)
    result = project_text_locations(descriptor, tokens, limit, gap, ocr_language=language)
    return (result if native else json.dumps(result, indent=2)) if args.get("format", "text") == "json" else render_text_locations(result)



def _tool_locate_text_batch(args: dict[str, Any], *, native=False) -> str | dict:
    if set(args) - {"source", "queries", "match_limit", "max_gap_ratio", "crop", "frame_index",
                    "page_index", "coordinate_frame", "color_mode", "ocr_language", "format"}:
        raise SourceError("locate_text_batch accepts only queries, source, match_limit, max_gap_ratio, crop, image selectors, ocr_language and format")
    _output_options(args)
    limit = args.get("match_limit", DEFAULT_MATCH_LIMIT)
    gap = args.get("max_gap_ratio")
    if "max_gap_ratio" in args and gap is None:
        raise SourceError("max_gap_ratio must be a number when supplied")
    tokens = validate_text_queries(args["queries"], limit, gap)
    language = _text_location_language(args)
    descriptor = _text_location_descriptor(args, language)
    result = project_text_locations_batch(descriptor, tokens, limit, gap, ocr_language=language)
    return (result if native else json.dumps(result, indent=2)) if args.get("format", "text") == "json" else render_text_locations_batch(result)


def _tool_inspect_region(args: dict[str, Any], *, native=False) -> str | dict:
    _output_options(args)
    coords = [crop_coordinate(key, args[key]) for key in ("x0", "y0", "x1", "y1")]
    x0, y0, x1, y1 = validate_crop(coords)
    descriptor = _extract_from_source(args["source"], modules=args.get("modules"),
                                      codes_backend=args.get("codes_backend", "opencv"),
                                      crop=(x0, y0, x1, y1),
                                      ocr_word_limit=args.get("ocr_word_limit", DEFAULT_OCR_WORD_LIMIT),
                                      ocr_word_extents=args.get("ocr_word_extents", False),
                                      frame_index=args.get("frame_index", 0),
                                      coordinate_frame=args.get("coordinate_frame", "native"),
                                      ocr_order=args.get("ocr_order", "spatial"),
                                      color_mode=args.get("color_mode", "decoded"),
                                      page_index=_page_option(args), table_text=args.get("table_text", True))
    return _render_descriptor(descriptor, args, native=native)


_BUILTIN_NAMES = frozenset(m.NAME for m in load_registry(enable_plugins=False))


def _probe_module(module) -> tuple[bool, str]:
    if module.NAME == "codes":
        from importlib.util import find_spec

        extra = "installed" if find_spec("zxingcpp") else f"needs the {codes.INSTALL_EXTRA}"
        return codes.cv2 is not None, f"opencv default, optional zxing {extra}"
    if module.NAME == "ocr":
        # Use the same wrapper the extractor actually loaded. A binary cannot
        # make OCR available if its optional Python dependency failed to import.
        reader = module.pytesseract
        if reader is None:
            return False, f"Python OCR support unavailable; install or check the {OCR_INSTALL_EXTRA}"
        try:
            version = reader.get_tesseract_version()
        except reader.TesseractNotFoundError:
            return False, "could not run the Tesseract executable; check installation and PATH"
        except Exception:
            return False, "could not verify Tesseract version; check the configured executable"
        return True, f"tesseract {version}"
    if module.NAME == "indexed_color":
        return True, "opt-in experimental lossy RGB grid"
    if module.NAME not in _BUILTIN_NAMES:
        # Third-party plugin: no built-in probe knows its dependencies, so
        # report it loaded rather than guessing at an unrelated one (cv2).
        return True, "plugin, loaded"
    try:
        import cv2  # noqa: F401 - probing the import is the point
    except ImportError:
        return False, "needs opencv-python"
    if module.NAME == "tables":
        return True, "ruled grid geometry; cell text needs working OCR (table_text=false skips cell reading)"
    if module.NAME == "diagram":
        return True, "opt-in box connections"
    if module.NAME == "containment":
        return True, "opt-in rectangular enclosures"
    if module.NAME == "scoped_diagram":
        return True, "opt-in diagram routes inside witnessed frames"
    if module.NAME == "page_outline":
        return True, "opt-in marked bright quadrilateral geometry"
    if module.NAME == "control_marks":
        return True, "opt-in outlined-mark geometry and interior ink"
    return True, "ready"


_TOOL_GUIDANCE = (
    "For an overview, use describe_image with the needed modules; for document text, "
    "use read_text. To find known observed words, use locate_text or locate_text_batch for several queries.",
    "For exact local raster colors, start with measure_color_palette if the RGB code is unknown. "
    "Use measure_color_regions for coverage, measure_color_runs for row or column intervals, "
    "or measure_color_connectivity for selected pixel groups.",
    "Use compare_pixel_changes when image coordinates already correspond; use compare_images "
    "for supported aligned appearance changes. Do not infer identity or alignment from exact counts.",
    "Use inspect_region for a closer look and capabilities to check optional readers. "
    "Missing, omitted or abstained evidence does not prove absence. Scene meaning, mood and identity "
    "are not established by these measurements.",
)


def _tool_capabilities(_args: dict[str, Any]) -> str:
    lines = [f"blindsight {__version__} — classical image analysis, no vision model",
             "", f"plugins: {'enabled' if _ENABLE_PLUGINS else 'disabled (set BLINDSIGHT_ENABLE_PLUGINS=1 to load third-party modules)'}",
             "", "modules:"]
    for module in _REGISTRY:
        ok, note = _probe_module(module)
        status = "available" if ok else "UNAVAILABLE"
        lines.append(f"  {module.NAME:<10} {status:<12} {note}")
    lines += [
        "",
        "choose the tool that answers the question:",
        *(f"  {line}" for line in _TOOL_GUIDANCE),
    ]
    return "\n".join(lines)


def _pair_tool(args: dict[str, Any], operation, render, names=("query", "reference"), *, native=False) -> str | dict:
    if args.get("coordinate_frame", "native") != "native":
        raise SourceError("pairwise operations do not accept display coordinates")
    if args.get("ocr_order", "spatial") != "spatial":
        raise SourceError("pairwise operations do not accept OCR order selection")
    if args.get("color_mode", "decoded") != "decoded":
        raise SourceError("pairwise operations do not accept ICC color conversion")
    # These tools cannot select a later decoder frame or TIFF page. An
    # explicit integer zero is the existing default, not a new selector.
    frame_index = args.get("frame_index", 0)
    validate_frame_index(frame_index)
    if frame_index != 0:
        raise SourceError("pairwise operations do not accept later frame selection")
    if "page_index" in args:
        raise SourceError("pairwise operations do not accept TIFF page selection")
    fmt = args.get("format", "text")
    if fmt not in ("text", "json"):
        raise SourceError("format must be text or json")
    for name in names:
        path = args[name]
        if not isinstance(path, str) or not os.path.isfile(path):
            raise SourceError(f"{name} must be an existing local image file")
    result=operation(args[names[0]], args[names[1]])
    return (result if native else json.dumps(result, indent=2)) if fmt == "json" else render(result)


def _tool_locate_image(args: dict[str, Any], *, native=False) -> str | dict:
    return _pair_tool(args, locate_image, render_location, native=native)


def _tool_compare_images(args: dict[str, Any], *, native=False) -> str | dict:
    return _pair_tool(args, compare_images, render_changes, native=native)


def _tool_compare_pixel_changes(args: dict[str, Any], *, native=False) -> str | dict:
    if set(args) - {"first", "second", "crop", "format", "sample_mode", "channel_tolerance"}:
        raise SourceError("compare_pixel_changes accepts only first, second, crop, sample_mode, channel_tolerance and format")
    if "channel_tolerance" in args and args["channel_tolerance"] is None:
        raise SourceError("channel_tolerance must be an integer from 0 to 254")
    fmt = args.get("format", "text")
    if fmt not in ("text", "json"):
        raise SourceError("format must be text or json")
    crop = validate_crop(args["crop"]) if "crop" in args else None
    for name in ("first", "second"):
        if not isinstance(args[name], str):
            raise SourceError(f"{name} must be an existing local image file")
    tolerance = {"channel_tolerance": args["channel_tolerance"]} if "channel_tolerance" in args else {}
    result = compare_pixel_changes(args["first"], args["second"], crop=crop, sample_mode=args.get("sample_mode", "rgb8"), **tolerance)
    return (result if native else json.dumps(result, indent=2)) if fmt == "json" else render_pixel_changes(result)


def _tool_find_occurrences(args: dict[str, Any], *, native=False) -> str | dict:
    mode = args.get("match_mode", "appearance")
    if not isinstance(mode, str) or mode not in MATCH_MODES:
        raise SelectionError("match_mode must be appearance or exact")
    if mode == "appearance":
        return _pair_tool(args, find_occurrences, render_occurrences, native=native)
    if set(args) - {"query", "reference", "format", "match_mode", "coordinate_frame",
                    "ocr_order", "color_mode", "frame_index", "page_index"}:
        raise SelectionError("exact occurrences accept local query and reference without extraction options")
    def operation(query, reference):
        return find_occurrences(query, reference, match_mode=mode)
    return _pair_tool(args, operation, render_occurrences, native=native)


def _tool_measure_viewport_overlap(args: dict[str, Any], *, native=False) -> str | dict:
    return _pair_tool(args, measure_viewport_overlap, render_viewport_overlap, ("first", "second"), native=native)


def _tool_measure_color_regions(args: dict[str, Any], *, native=False) -> str | dict:
    if set(args) - {"source", "color", "tolerance", "min_pixels", "crop", "format"}:
        raise SourceError("measure_color_regions accepts only source, color, tolerance, min_pixels, crop and format")
    fmt = args.get("format", "text")
    if fmt not in ("text", "json"):
        raise SourceError("format must be text or json")
    crop = validate_crop(args["crop"]) if "crop" in args else None
    source = args["source"]
    if not isinstance(source, str) or not os.path.isfile(source):
        raise SourceError("source must be an existing local image file")
    result = measure_color_regions(source, args["color"], tolerance=args.get("tolerance", 0),
                                   min_pixels=args.get("min_pixels", 1), crop=crop)
    return (result if native else json.dumps(result, indent=2)) if fmt == "json" else render_color_regions(result)


def _tool_measure_color_regions_batch(args: dict[str, Any], *, native=False) -> str | dict:
    if set(args) - {"source", "queries", "format"}:
        raise SourceError("measure_color_regions_batch accepts only source, queries and format")
    fmt = args.get("format", "text")
    if fmt not in ("text", "json"):
        raise SourceError("format must be text or json")
    source = args["source"]
    if not isinstance(source, str):
        raise SourceError("source must be an existing local image file")
    # The public batch validates every query before checking or opening the path.
    result = measure_color_regions_batch(source, args["queries"])
    return (result if native else json.dumps(result, indent=2)) if fmt == "json" else render_color_regions_batch(result)


def _tool_measure_color_runs(args: dict[str, Any], *, native=False) -> str | dict:
    fmt = args.get("format", "text")
    if fmt not in ("text", "json"):
        raise SourceError("format must be text or json")
    source = args["source"]
    if not isinstance(source, str):
        raise SourceError("source must be an existing local image file")
    result = run_color_query(source, {k: v for k, v in args.items() if k not in ("source", "format")})
    return (result if native else json.dumps(result, indent=2)) if fmt == "json" else render_color_runs(result)


def _tool_measure_color_connectivity(args: dict[str, Any], *, native=False) -> str | dict:
    fmt = args.get("format", "text")
    if fmt not in ("text", "json"):
        raise SourceError("format must be text or json")
    source = args["source"]
    if not isinstance(source, str):
        raise SourceError("source must be an existing local image file")
    result = run_connectivity_query(source, {k: v for k, v in args.items() if k not in ("source", "format")})
    return (result if native else json.dumps(result, indent=2)) if fmt == "json" else render_color_connectivity(result)


def _tool_measure_color_palette(args: dict[str, Any], *, native=False) -> str | dict:
    if set(args) - {"source", "limit", "crop", "format"}:
        raise SourceError("measure_color_palette accepts only source, limit, crop and format")
    fmt = args.get("format", "text")
    if fmt not in ("text", "json"):
        raise SourceError("format must be text or json")
    source = args["source"]
    if not isinstance(source, str):
        raise SourceError("source must be an existing local image file")
    crop = validate_crop(args["crop"]) if "crop" in args else None
    result = measure_color_palette(source, limit=args.get("limit", DEFAULT_COLOR_LIMIT), crop=crop)
    return (result if native else json.dumps(result, indent=2)) if fmt == "json" else render_color_palette(result)


def _tool_map_region(args: dict[str, Any], *, native=False) -> str | dict:
    if set(args) - {"location", "region", "direction", "crop", "format"}:
        raise SourceError("map_region accepts only location, region, direction, crop and format")
    fmt = args.get("format", "text")
    if fmt not in ("text", "json"):
        raise SourceError("format must be text or json")
    try:
        result = map_region(args["location"], args["region"],
                            direction=args.get("direction", DIRECTIONS[0]), crop=args.get("crop"))
    except ValueError as exc:
        raise SourceError(str(exc)) from exc
    return (result if native else json.dumps(result, indent=2)) if fmt == "json" else render_region_mapping(result)


def _tool_measure_region_retention(args: dict[str, Any], *, native=False) -> str | dict:
    if set(args) - {"location", "region", "crop", "format"}:
        raise SourceError("measure_region_retention accepts only location, region, crop and format")
    fmt = args.get("format", "text")
    if fmt not in ("text", "json"):
        raise SourceError("format must be text or json")
    try:
        result = measure_region_retention(args["location"], args["region"], crop=args.get("crop"))
    except ValueError as exc:
        raise SourceError(str(exc)) from exc
    return (result if native else json.dumps(result, indent=2)) if fmt == "json" else render_region_retention(result)


_TOOL_HANDLERS = {
    "describe_image": _tool_describe_image,
    "read_text": _tool_read_text,
    "locate_text": _tool_locate_text,
    "locate_text_batch": _tool_locate_text_batch,
    "inspect_region": _tool_inspect_region,
    "capabilities": _tool_capabilities,
    "locate_image": _tool_locate_image,
    "compare_images": _tool_compare_images,
    "compare_pixel_changes": _tool_compare_pixel_changes,
    "find_occurrences": _tool_find_occurrences,
    "measure_viewport_overlap": _tool_measure_viewport_overlap,
    "measure_color_regions": _tool_measure_color_regions,
    "measure_color_regions_batch": _tool_measure_color_regions_batch,
    "measure_color_runs": _tool_measure_color_runs,
    "measure_color_connectivity": _tool_measure_color_connectivity,
    "measure_color_palette": _tool_measure_color_palette,
    "map_region": _tool_map_region,
    "measure_region_retention": _tool_measure_region_retention,
}


# ---------------------------------------------------------------------------
# JSON-RPC plumbing


def _result(msg_id: Any, result: dict[str, Any]) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": msg_id, "result": result}


def _error(msg_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": msg_id,
            "error": {"code": code, "message": message}}


def _tool_text(text: str, is_error: bool = False) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": text}], "isError": is_error}


def _handle_initialize(params: dict[str, Any]) -> dict[str, Any]:
    requested = params.get("protocolVersion")
    version = requested if requested in _PROTOCOL_VERSIONS else _PROTOCOL_VERSIONS[0]
    return {
        "protocolVersion": version,
        "capabilities": {"tools": {}},
        "serverInfo": {"name": "blindsight", "version": __version__},
        "instructions": "Blindsight measures images locally. " + " ".join(_TOOL_GUIDANCE),
    }


def _list_tools(json_only: bool) -> list[dict]:
    if not json_only:
        return _TOOLS
    tools = []
    for tool in _TOOLS:
        schema = OUTPUT_SCHEMAS.get(tool["name"])
        if schema is None:
            tools.append(tool)
            continue
        # Never mutate the legacy definitions. An advertised outputSchema
        # applies to every successful invocation, not just format=json.
        properties = dict(tool["inputSchema"]["properties"])
        properties.pop("max_chars", None)
        properties["format"] = {"type": "string", "enum": ["json"], "default": "json"}
        tools.append({**tool, "inputSchema": {**tool["inputSchema"], "properties": properties},
                      "outputSchema": schema,
                      "description": tool["description"] + " Returns JSON evidence in this server mode."})
    return tools


def _handle_tools_call(params: dict[str, Any], *, structured=False, json_only=False) -> dict[str, Any]:
    name = params.get("name")
    handler = _TOOL_HANDLERS.get(name)
    if handler is None:
        raise KeyError(name)
    args = params.get("arguments", {})
    if not isinstance(args, dict):
        return _tool_text("error: arguments must be an object", is_error=True)
    try:
        if "match_mode" in args and name != "find_occurrences":
            raise SelectionError("match_mode is supported only by find_occurrences")
        if "channel_tolerance" in args and name != "compare_pixel_changes":
            raise SelectionError("channel_tolerance is supported only by compare_pixel_changes")
        if "ocr_language" in args and name not in ("locate_text", "locate_text_batch"):
            raise SelectionError("ocr_language is supported only by locate_text and locate_text_batch")
        if "table_text" in args and name not in ("describe_image", "inspect_region"):
            raise SelectionError("table_text is supported only by describe_image and inspect_region")
        if structured and name in OUTPUT_SCHEMAS:
            if json_only:
                if args.get("format", "json") != "json":
                    raise SourceError("JSON-only MCP mode requires format=json")
                args = {**args, "format": "json"}
            if args.get("format") == "json":
                data = handler(args, native=True)
                if not isinstance(data, dict):
                    raise SourceError("native evidence must be an object")
                if name in ("describe_image", "inspect_region"):
                    # Third-party modules are expected to return dictionaries,
                    # but old text JSON tolerated arbitrary plugin JSON values.
                    # Do not advertise schema-valid evidence for a broken module.
                    if any(not isinstance(module["data"], dict)
                           for module in data["modules"].values()):
                        raise SourceError("native module evidence must be an object")
                # Keep the same JSON TextContent for older client rendering.
                # Strict JSON rejects nonfinite plugin values instead of emitting
                # invalid JSON-RPC or inventing replacements.
                text = json.dumps(data, indent=2, allow_nan=False)
                return {**_tool_text(text), "structuredContent": data}
        return _tool_text(handler(args))
    except (SourceError, SelectionError) as exc:
        return _tool_text(f"error: {exc}", is_error=True)
    except KeyError as exc:
        return _tool_text(f"error: missing required argument {exc}",
                          is_error=True)
    except Exception as exc:  # defensive: a bad image must not kill the server
        return _tool_text(f"error: could not process image: {exc}",
                          is_error=True)


def handle_message(message: Any, *, protocol_version: str | None = None) -> dict[str, Any] | None:
    """Handle one decoded JSON-RPC message; None means nothing to send."""
    if (not isinstance(message, dict) or message.get("jsonrpc") != "2.0"
            or not isinstance(message.get("method"), str)):
        return _error(None, -32600, "invalid request")

    # Notifications are one-way. In particular, a missing initialize ID
    # must not renegotiate an existing session, or invoke image tools.
    if "id" not in message:
        return None
    method = message["method"]
    msg_id = message["id"]
    # MCP requires an integer or string ID (not null, bool or a fraction).
    if type(msg_id) not in (int, str):
        return _error(None, -32600, "request ID must be a string or integer")
    params = message.get("params", {})
    if not isinstance(params, dict):
        return _error(msg_id, -32602, "params must be an object")

    structured = protocol_version == _STRUCTURED_PROTOCOL
    json_only = structured and _JSON_ONLY
    try:
        if method == "initialize":
            requested = params.get("protocolVersion")
            if not isinstance(requested, str) or not requested:
                return _error(msg_id, -32602, "protocolVersion must be a nonempty string")
            return _result(msg_id, _handle_initialize(params))
        if method == "ping":
            return _result(msg_id, {})
        if method == "tools/list":
            return _result(msg_id, {"tools": _list_tools(json_only)})
        if method == "tools/call":
            if not isinstance(params.get("name"), str):
                return _error(msg_id, -32602, "tool name must be a string")
            try:
                return _result(msg_id, _handle_tools_call(params, structured=structured, json_only=json_only))
            except KeyError as exc:
                return _error(msg_id, -32602, f"unknown tool: {exc}")
        return _error(msg_id, -32601, f"method not found: {method}")
    except Exception:  # last-resort guard, not a tool processing error
        return _error(msg_id, -32603, "internal server error")


def _reject_json_constant(value: str) -> None:
    raise ValueError(f"invalid JSON constant: {value}")


def serve(stdin=None, stdout=None) -> int:
    """Run the newline-delimited JSON-RPC loop until stdin closes."""
    # Read bytes on real stdio rather than letting a text wrapper replace,
    # surrogate-escape or abort on malformed UTF-8 before frame recovery.
    stdin = stdin if stdin is not None else getattr(sys.stdin, "buffer", sys.stdin)
    binary_stdout = stdout is None and hasattr(sys.stdout, "buffer")
    stdout = stdout if stdout is not None else getattr(sys.stdout, "buffer", sys.stdout)

    def send(payload: dict[str, Any]) -> None:
        line = json.dumps(payload, ensure_ascii=True, allow_nan=False) + "\n"
        stdout.write(line.encode("ascii") if binary_stdout else line)
        stdout.flush()

    protocol_version = None
    while raw := stdin.readline(_MAX_FRAME + 1):
        if len(raw) > _MAX_FRAME:
            newline = b"\n" if isinstance(raw, bytes) else "\n"
            while raw and not raw.endswith(newline):
                raw = stdin.readline(65536)
            send(_error(None, -32600, "request exceeds frame limit"))
            continue
        try:
            if isinstance(raw, bytes):
                raw = raw.decode("utf-8")
            raw = raw.strip(" \t\r\n")
            if not raw:
                continue
            message = json.loads(raw, parse_constant=_reject_json_constant)
        except (ValueError, RecursionError):
            send(_error(None, -32700, "parse error: invalid JSON or UTF-8"))
            continue
        # Keep the server's existing line-per-response batch compatibility;
        # an empty batch, however, is an invalid request.
        if isinstance(message, list) and not message:
            send(_error(None, -32600, "invalid request"))
            continue
        for msg in message if isinstance(message, list) else [message]:
            response = handle_message(msg, protocol_version=protocol_version)
            if response is not None:
                if (isinstance(msg, dict) and msg.get("method") == "initialize"
                        and "result" in response):
                    protocol_version = response["result"]["protocolVersion"]
                send(response)
    return 0


def main() -> int:
    try:
        return serve()
    except KeyboardInterrupt:  # pragma: no cover - clean Ctrl-C exit
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
