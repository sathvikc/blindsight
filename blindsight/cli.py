"""Command-line interface for Blindsight."""

from __future__ import annotations

import argparse
import json
import sys

from . import __version__
from .context import DEFAULT_OCR_WORD_LIMIT, MAX_OCR_WORD_LIMIT
from .extractor import SelectionError, extract
from .image_relation import locate_image, render_location
from .image_changes import compare_images, render_changes
from .pixel_changes import SAMPLE_MODES, compare_pixel_changes, render_pixel_changes
from .image_occurrences import MATCH_MODES, find_occurrences, render_occurrences
from .viewport_overlap import measure_viewport_overlap, render_viewport_overlap
from .color_regions import (measure_color_regions, measure_color_regions_batch,
                            render_color_regions, render_color_regions_batch)
from .color_runs import run_color_query, render_color_runs
from .color_connectivity import run_connectivity_query, render_color_connectivity
from .color_palette import DEFAULT_COLOR_LIMIT, measure_color_palette, render_color_palette
from .region_mapping import DIRECTIONS, map_region, render_region_mapping
from .region_retention import measure_region_retention, render_region_retention
from .modules import REGISTRY, codes
from .text_locations import (DEFAULT_MATCH_LIMIT, locate_text, locate_text_batch,
                             render_text_locations, render_text_locations_batch)

_ALL_MODULES = [m.NAME for m in REGISTRY]


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="blindsight",
        description="Turn an image into a structured text descriptor for LLMs.",
    )
    parser.add_argument("image", help="path to the input image (saved location JSON for --map-region or --measure-retention)")
    pair = parser.add_mutually_exclusive_group()
    pair.add_argument("--locate-text", metavar="QUERY", action="append", help="locate exact observed OCR tokens")
    pair.add_argument("--locate-texts", metavar="JSON_LIST", action="append",
                      help="locate 1–8 literal queries on one OCR extraction")
    pair.add_argument("--locate-in", metavar="REFERENCE",
                      help="opt-in: locate a whole input query in a reference image")
    pair.add_argument("--compare-to", metavar="REFERENCE",
                      help="opt-in: report localized appearance differences against a reference")
    pair.add_argument("--compare-pixels-to", metavar="SECOND", action="append",
                      help="opt-in: count exact changes at matching native coordinates (no alignment)")
    pair.add_argument("--find-occurrences-in", metavar="REFERENCE",
                      help="opt-in: find witnessed same-scale local patches in a reference")
    pair.add_argument("--overlap-with", metavar="SECOND",
                      help="opt-in: measure a vertical overlap between two viewport images")
    pair.add_argument("--measure-color", metavar="#RRGGBB",
                      help="opt-in: report native RGB pixel occupancy and connected regions")
    pair.add_argument("--measure-colors", metavar="JSON_LIST", action="append",
                      help="opt-in: measure 1–8 native color queries from one decode")
    pair.add_argument("--measure-color-runs", metavar="JSON_OBJECT", action="append",
                      help="opt-in: measure color intervals on up to 32 native rows or columns")
    pair.add_argument("--measure-color-connectivity", metavar="JSON_OBJECT", action="append",
                      help="opt-in: group up to 32 native points by connected matching color")
    pair.add_argument("--measure-color-palette", action="store_true",
                      help="opt-in: list actual decoded RGB8 colors by exact frequency")
    pair.add_argument("--map-region", type=float, nargs=4, metavar=("X0", "Y0", "X1", "Y1"),
                      help="map a normalized region using saved location/comparison JSON")
    pair.add_argument("--measure-retention", type=float, nargs=4, metavar=("X0", "Y0", "X1", "Y1"),
                      help="estimate reference-region geometry retained in a located query using saved JSON")
    parser.add_argument("--text-match-limit", type=int, default=None, help="maximum returned observed text candidates (1–32)")
    parser.add_argument("--text-max-gap-ratio", type=float, default=None, help="optional horizontal gap policy for observed text")
    parser.add_argument("--ocr-language", action="append", metavar="LANG",
                        help="known-text only: one or two installed language codes, e.g. hin or eng+tel")
    parser.add_argument("--pixel-sample-mode", choices=SAMPLE_MODES, default=None,
                        help="exact comparison only: rgb8 (default) or unsigned grayscale PNG16")
    parser.add_argument("--pixel-channel-tolerance", type=int, action="append", metavar="N",
                        help="RGB8 comparison only: count any channel difference greater than N (0–254)")
    parser.add_argument("--occurrence-match-mode", choices=MATCH_MODES, action="append",
                        help="occurrences only: appearance (default) or exact native RGB8 windows")
    parser.add_argument("--crop", type=float, nargs=4, metavar=("X0", "Y0", "X1", "Y1"),
                      help="inspect or measure a normalized region of the original analyzed image")
    parser.add_argument("--map-direction", choices=DIRECTIONS, default=None,
                        help="mapping direction (default query_to_reference)")
    parser.add_argument("--map-crop", metavar="CROP_JSON",
                        help="saved native inspect_region JSON or region metadata for crop-local input")
    parser.add_argument("--palette-limit", type=int, default=None,
                        help="maximum exact palette colors (1–64; default 16)")
    parser.add_argument("--color-tolerance", type=int, default=None,
                        help="inclusive per-channel difference (0–255; color query only)")
    parser.add_argument("--color-min-pixels", type=int, default=None,
                        help="minimum component list size (color query only)")
    parser.add_argument("-o", "--output",
                        help="write the descriptor to this file instead of stdout")
    parser.add_argument("-f", "--format", choices=("text", "json"), default="text",
                        help="output format (default: text)")
    parser.add_argument("-m", "--modules",
                        help=f"comma-separated subset to run. built-in choices: {','.join(_ALL_MODULES)} "
                             "(diagram, containment, scoped_diagram, page_outline, control_marks and indexed_color require explicit selection; add --enable-plugins for third-party modules)")
    parser.add_argument("--max-chars", type=int, help="optional text output character budget (whole sections only)")
    parser.add_argument("--codes-backend", choices=codes.BACKENDS, default="opencv",
                        help=f"decoder for codes (zxing requires the {codes.INSTALL_EXTRA})")
    parser.add_argument("--ocr-word-limit", type=int, default=None,
                        help=f"maximum OCR word centers in JSON ({DEFAULT_OCR_WORD_LIMIT}–{MAX_OCR_WORD_LIMIT})")
    parser.add_argument("--frame-index", type=int, default=0,
                        help="decoder frame index (0 default); later GIF/WebP/AVIF and strict APNG, 0–31")
    parser.add_argument("--page-index", type=int, help="explicit zero-based classic TIFF main-directory index, 0–511")
    parser.add_argument("--coordinate-frame", choices=("native", "display"), default="native",
                        help="native decoder coordinates, or explicit display EXIF coordinates (still JPEG/PNG/single-page classic TIFF)")
    parser.add_argument("--color-mode", choices=("decoded", "icc-srgb"), default="decoded",
                        help="decoded colors (default), or convert embedded RGB/gray matrix ICC to 8-bit sRGB")
    parser.add_argument("--ocr-order", choices=("spatial", "engine"), default=None,
                        help="keep existing spatial OCR order or the native engine sequence (not verified human order)")
    parser.add_argument("--no-table-text", action="store_true",
                        help="skip only table cell text (requires tables module; general OCR may still run)")
    parser.add_argument("--ocr-word-extents", action="store_true",
                        help="include measured OCR word bounds and confidence")
    parser.add_argument("--enable-plugins", action="store_true",
                        help="also discover and run third-party modules registered "
                             "under the 'blindsight.modules' entry-point group")
    parser.add_argument("--version", action="version",
                        version=f"blindsight {__version__}")
    return parser


def _mapping_json(path: str):
    # Explicit local JSON input; don't accidentally read an unlimited file.
    limit = 8 * 1024 * 1024
    with open(path, "rb") as fh:
        data = fh.read(limit + 1)
    if len(data) > limit:
        raise ValueError("mapping JSON exceeds 8 MiB")
    return json.loads(data)


def _batch_queries_json(value: str, label: str = "color query list", max_bytes: int = 16384):
    if len(value.encode("utf-8")) > max_bytes:
        raise ValueError(f"{label} exceeds {max_bytes // 1024} KiB")

    def unique_object(pairs):
        result = {}
        for key, item in pairs:
            if key in result:
                raise ValueError(f"duplicate query key: {key}")
            result[key] = item
        return result

    def reject_constant(constant):
        raise ValueError(f"invalid JSON constant: {constant}")

    return json.loads(value, object_pairs_hook=unique_object, parse_constant=reject_constant)


def _write_result(rendered: str, output: str | None, fmt: str, label: str) -> int:
    if not output:
        try:
            print(rendered)
        except UnicodeError:
            print("error: could not write stdout: output encoding cannot represent this text", file=sys.stderr)
            return 1
        except OSError as exc:
            print(f"error: could not write stdout: {exc}", file=sys.stderr)
            return 1
        return 0
    try:
        with open(output, "w", encoding="utf-8") as fh:
            fh.write(rendered + "\n")
    except UnicodeError:
        print(f"error: could not write output: {output}: cannot encode this text as UTF-8", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"error: could not write output: {output}: {exc.strerror or exc}", file=sys.stderr)
        return 1
    print(f"wrote {fmt} {label} to {output}", file=sys.stderr)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    if args.no_table_text and (args.measure_color_palette or any(value is not None for value in (
            args.locate_text, args.locate_texts, args.locate_in, args.compare_to, args.compare_pixels_to,
            args.find_occurrences_in, args.overlap_with, args.measure_color, args.measure_colors,
            args.measure_color_runs, args.measure_color_connectivity, args.map_region, args.measure_retention))):
        parser.error("--no-table-text is only for ordinary extraction")
    if args.locate_text is not None:
        if len(args.locate_text) != 1:
            parser.error("--locate-text requires exactly one query")
        args.locate_text = args.locate_text[0]
    if args.locate_texts is not None and len(args.locate_texts) != 1:
        parser.error("--locate-texts requires one JSON list")
    if args.ocr_language is not None:
        if len(args.ocr_language) != 1:
            parser.error("--ocr-language requires exactly one ordered language choice")
        args.ocr_language = args.ocr_language[0]
    explicit_ocr_selection = args.ocr_word_limit is not None or args.ocr_order is not None
    if args.ocr_word_limit is None:
        args.ocr_word_limit = DEFAULT_OCR_WORD_LIMIT
    if args.ocr_order is None:
        args.ocr_order = "spatial"
    if args.locate_text is None and args.locate_texts is None and (args.text_match_limit is not None or args.text_max_gap_ratio is not None or args.ocr_language is not None):
        print("error: text query options require --locate-text or --locate-texts", file=sys.stderr)
        return 2
    if args.measure_colors is not None and len(args.measure_colors) != 1:
        parser.error("--measure-colors requires one JSON list")
    if args.measure_color_runs is not None and len(args.measure_color_runs) != 1:
        parser.error("--measure-color-runs requires one JSON object")
    if args.measure_color_connectivity is not None and len(args.measure_color_connectivity) != 1:
        parser.error("--measure-color-connectivity requires one JSON object")
    if args.compare_pixels_to is not None and len(args.compare_pixels_to) != 1:
        parser.error("--compare-pixels-to requires one second image")
    if args.pixel_sample_mode is not None and args.compare_pixels_to is None:
        print("error: --pixel-sample-mode requires --compare-pixels-to", file=sys.stderr)
        return 2
    if args.pixel_channel_tolerance is not None:
        if len(args.pixel_channel_tolerance) != 1:
            parser.error("--pixel-channel-tolerance requires one integer")
        if args.compare_pixels_to is None:
            parser.error("--pixel-channel-tolerance requires --compare-pixels-to")
        if args.pixel_sample_mode == "gray16":
            parser.error("--pixel-channel-tolerance requires rgb8 sample mode")
        if not 0 <= args.pixel_channel_tolerance[0] <= 254:
            parser.error("--pixel-channel-tolerance must be an integer from 0 to 254")
    if args.occurrence_match_mode is not None:
        if len(args.occurrence_match_mode) != 1:
            parser.error("--occurrence-match-mode requires one mode")
        if args.find_occurrences_in is None:
            parser.error("--occurrence-match-mode requires --find-occurrences-in")
    if args.crop is not None and any(value is not None for value in (
            args.locate_in, args.compare_to, args.find_occurrences_in, args.overlap_with,
            args.map_region, args.measure_retention, args.measure_colors, args.measure_color_runs, args.measure_color_connectivity)):
        if args.measure_colors is not None:
            parser.error("--crop is not allowed with --measure-colors; use crop in each query")
        if args.measure_color_runs is not None:
            parser.error("--crop is not allowed with --measure-color-runs; use native positions and span")
        if args.measure_color_connectivity is not None:
            parser.error("--crop is not allowed with --measure-color-connectivity; points use the full native image")
        parser.error("--crop is not allowed with pairwise or mapping operations")

    if not args.measure_color_palette and args.palette_limit is not None:
        print("error: --palette-limit requires --measure-color-palette", file=sys.stderr)
        return 2
    if args.measure_color is None and (args.color_tolerance is not None or args.color_min_pixels is not None):
        print("error: color options require --measure-color", file=sys.stderr)
        return 2
    if args.map_region is None and (args.map_direction is not None or (args.map_crop is not None and args.measure_retention is None)):
        print("error: mapping options require --map-region", file=sys.stderr)
        return 2
    if args.locate_text is not None or args.locate_texts is not None:
        if (args.modules is not None or args.max_chars is not None or args.enable_plugins
                or args.codes_backend != "opencv" or explicit_ocr_selection or args.ocr_word_extents):
            flag = "--locate-text" if args.locate_text is not None else "--locate-texts"
            print(f"error: {flag} selects engine OCR and its word geometry automatically", file=sys.stderr)
            return 2
        try:
            if args.locate_texts is not None:
                try:
                    queries = _batch_queries_json(args.locate_texts[0], "text query list", 65536)
                except (ValueError, RecursionError) as exc:
                    raise SelectionError(f"invalid --locate-texts JSON list: {exc}") from None
                operation, render = locate_text_batch, render_text_locations_batch
            else:
                queries = args.locate_text
                operation, render = locate_text, render_text_locations
            result = operation(args.image, queries,
                match_limit=DEFAULT_MATCH_LIMIT if args.text_match_limit is None else args.text_match_limit,
                max_gap_ratio=args.text_max_gap_ratio, crop=args.crop, frame_index=args.frame_index,
                page_index=args.page_index, coordinate_frame=args.coordinate_frame, color_mode=args.color_mode,
                ocr_language=args.ocr_language)
            rendered = json.dumps(result, indent=2) if args.format == "json" else render(result)
        except SelectionError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        except (OSError, ValueError) as exc:
            print(f"error: could not locate text: {exc}", file=sys.stderr)
            return 1
        return _write_result(rendered, args.output, args.format, "text locations")

    if args.measure_retention is not None:
        if (args.modules is not None or args.max_chars is not None
                or args.codes_backend != "opencv" or args.enable_plugins
                or args.ocr_word_limit != DEFAULT_OCR_WORD_LIMIT or args.ocr_word_extents
                or args.page_index is not None or args.frame_index != 0 or args.coordinate_frame != "native"
                or args.ocr_order != "spatial" or args.color_mode != "decoded"):
            print("error: --measure-retention does not accept extraction options", file=sys.stderr)
            return 2
        try:
            result = measure_region_retention(_mapping_json(args.image), args.measure_retention,
                crop=_mapping_json(args.map_crop) if args.map_crop is not None else None)
            rendered = json.dumps(result, indent=2) if args.format == "json" else render_region_retention(result)
        except (OSError, ValueError) as exc:
            print(f"error: could not measure retention: {exc}", file=sys.stderr)
            return 1
        return _write_result(rendered, args.output, args.format, "region retention")

    if args.map_region is not None:
        if (args.modules is not None or args.max_chars is not None
                or args.codes_backend != "opencv" or args.enable_plugins
                or args.ocr_word_limit != DEFAULT_OCR_WORD_LIMIT or args.ocr_word_extents
                or args.page_index is not None or args.frame_index != 0 or args.coordinate_frame != "native"
                or args.ocr_order != "spatial" or args.color_mode != "decoded"):
            print("error: --map-region does not accept extraction options", file=sys.stderr)
            return 2
        try:
            result = map_region(_mapping_json(args.image), args.map_region,
                direction=args.map_direction or DIRECTIONS[0],
                crop=_mapping_json(args.map_crop) if args.map_crop is not None else None)
            rendered = json.dumps(result, indent=2) if args.format == "json" else render_region_mapping(result)
        except (OSError, ValueError) as exc:
            print(f"error: could not map region: {exc}", file=sys.stderr)
            return 1
        return _write_result(rendered, args.output, args.format, "mapped region")

    if args.measure_color_palette or any(value is not None for value in (args.measure_color, args.measure_colors,
                                           args.measure_color_runs, args.measure_color_connectivity)):
        if (args.modules is not None or args.max_chars is not None
                or args.codes_backend != "opencv" or args.enable_plugins
                or args.ocr_word_limit != DEFAULT_OCR_WORD_LIMIT or args.ocr_word_extents
                or args.page_index is not None or args.frame_index != 0 or args.coordinate_frame != "native"
                or args.ocr_order != "spatial" or args.color_mode != "decoded"):
            option = ("--measure-color-palette" if args.measure_color_palette else
                      "--measure-color-connectivity" if args.measure_color_connectivity is not None
                      else "--measure-color-runs" if args.measure_color_runs is not None
                      else "--measure-color" if args.measure_colors is None else "--measure-colors")
            print(f"error: {option} does not accept extraction options", file=sys.stderr)
            return 2
        try:
            if args.measure_color_palette:
                result = measure_color_palette(args.image, crop=args.crop,
                    limit=DEFAULT_COLOR_LIMIT if args.palette_limit is None else args.palette_limit)
                render = render_color_palette
            elif args.measure_color_connectivity is not None:
                result = run_connectivity_query(args.image, _batch_queries_json(args.measure_color_connectivity[0]))
                render = render_color_connectivity
            elif args.measure_color_runs is not None:
                result = run_color_query(args.image, _batch_queries_json(args.measure_color_runs[0]))
                render = render_color_runs
            elif args.measure_colors is not None:
                result = measure_color_regions_batch(args.image, _batch_queries_json(args.measure_colors[0]))
                render = render_color_regions_batch
            else:
                result = measure_color_regions(args.image, args.measure_color,
                    tolerance=0 if args.color_tolerance is None else args.color_tolerance,
                    min_pixels=1 if args.color_min_pixels is None else args.color_min_pixels,
                    crop=args.crop)
                render = render_color_regions
            rendered = json.dumps(result, indent=2) if args.format == "json" else render(result)
        except Exception as exc:
            print(f"error: could not measure color pixels: {exc}", file=sys.stderr)
            return 1
        return _write_result(rendered, args.output, args.format, "color evidence")

    pair_options = (
        (args.locate_in, "--locate-in", "location", locate_image, render_location, "locate"),
        (args.compare_to, "--compare-to", "comparison", compare_images, render_changes, "compare"),
        (args.compare_pixels_to[0] if args.compare_pixels_to is not None else None,
         "--compare-pixels-to", "exact pixel changes", compare_pixel_changes, render_pixel_changes, "compare pixels of"),
        (args.find_occurrences_in, "--find-occurrences-in", "occurrences", find_occurrences, render_occurrences, "find occurrences of"),
        (args.overlap_with, "--overlap-with", "viewport overlap", measure_viewport_overlap, render_viewport_overlap, "measure overlap of"),
    )
    selected_pair = next((p for p in pair_options if p[0] is not None), None)
    if selected_pair is not None:
        reference, option, pair_label, operation, render, verb = selected_pair
        if (args.modules is not None or args.max_chars is not None
                or args.codes_backend != "opencv" or args.enable_plugins
                or args.ocr_word_limit != DEFAULT_OCR_WORD_LIMIT or args.ocr_word_extents or args.page_index is not None or args.frame_index != 0
                or args.coordinate_frame != "native" or args.ocr_order != "spatial" or args.color_mode != "decoded"):
            print(f"error: {option} does not accept extraction options", file=sys.stderr)
            return 2
        try:
            tolerance = ({"channel_tolerance": args.pixel_channel_tolerance[0]}
                         if args.pixel_channel_tolerance is not None else {})
            if option == "--compare-pixels-to":
                result = operation(args.image, reference, crop=args.crop, sample_mode=args.pixel_sample_mode or "rgb8", **tolerance)
            elif args.occurrence_match_mode is not None:
                result = operation(args.image, reference, match_mode=args.occurrence_match_mode[0])
            else:
                result = operation(args.image, reference)
            rendered=json.dumps(result,indent=2) if args.format=="json" else render(result)
        except Exception as exc:
            print(f"error: could not {verb} image: {exc}", file=sys.stderr)
            return 1
        return _write_result(rendered, args.output, args.format, pair_label)

    if args.max_chars is not None and (args.max_chars < 1 or args.format != "text"):
        print("error: --max-chars requires positive text budget", file=sys.stderr)
        return 2
    modules = args.modules.split(",") if args.modules is not None else None
    try:
        descriptor = extract(args.image, modules=modules, codes_backend=args.codes_backend,
                             enable_plugins=args.enable_plugins, ocr_word_limit=args.ocr_word_limit,
                             ocr_word_extents=args.ocr_word_extents, frame_index=args.frame_index,
                             coordinate_frame=args.coordinate_frame, ocr_order=args.ocr_order,
                             color_mode=args.color_mode, page_index=args.page_index, crop=args.crop,
                             table_text=not args.no_table_text)
    except SelectionError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except FileNotFoundError:
        print(f"error: image not found: {args.image}", file=sys.stderr)
        return 1
    except Exception as exc:  # surface load/decoding errors cleanly
        print(f"error: could not process image: {exc}", file=sys.stderr)
        return 1

    try:
        rendered = (json.dumps(descriptor.to_json(), indent=2)
                    if args.format == "json" else descriptor.to_text(max_chars=args.max_chars))
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    return _write_result(rendered, args.output, args.format, "descriptor")


if __name__ == "__main__":
    raise SystemExit(main())
