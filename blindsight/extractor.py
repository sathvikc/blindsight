"""Extraction orchestrator.

Loads the image once, runs every registered module against the shared context,
and collects results. A module that raises is recorded as unavailable — one
module's failure never aborts the descriptor.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from functools import partial
from os import PathLike, fspath
import re

from . import layout
from .animation import MAX_FRAME_INDEX
from .tiff_pages import validate_page_index as _validate_page_index
from .color_management import validate_color_mode as _validate_color_mode
from .context import DEFAULT_OCR_WORD_LIMIT, MAX_OCR_WORD_LIMIT, ModuleUnavailable, load_context, _load_ocr_context, validate_coordinate_frame as _validate_coordinate_frame
from .descriptor import ImageDescriptor, ModuleResult
from .modules import OPT_IN, codes, ocr, tables, load_registry


def extract(path: str | PathLike[str], modules: Iterable[str] | None = None,
            enable_plugins: bool = False, *, codes_backend: str = "opencv",
            ocr_word_limit: int = DEFAULT_OCR_WORD_LIMIT,
            ocr_word_extents: bool = False, frame_index: int = 0,
            coordinate_frame: str = "native", ocr_order: str = "spatial", color_mode: str = "decoded", page_index: int | None = None,
            crop: tuple[float, float, float, float] | list[float] | None = None,
            table_text: bool = True) -> ImageDescriptor:
    """Extract a structured descriptor from the image at ``path``.

    Args:
        path: Filesystem path to the image (str or str-backed PathLike).
        modules: Optional subset of module names to run (e.g. ``["ocr",
            "colors"]``). ``None`` runs the default modules. Select "diagram", "containment", "scoped_diagram", "page_outline", "control_marks" or "indexed_color" explicitly.
        enable_plugins: Also discover and run third-party modules registered
            via the ``blindsight.modules`` entry-point group (see
            :mod:`blindsight.plugins`). Off by default: a plugin runs
            arbitrary third-party code, so it must be opted into explicitly.

        codes_backend: "opencv" (default) or "zxing" (requires the codes extra).
        ocr_word_limit: Limit returned OCR word centers (80–2000, default 80).
            Does not limit recognized text or line boxes.
        ocr_word_extents: Include measured word quadrilaterals and native confidence.
        ocr_order: "spatial" (default), or preserve original winning Tesseract "engine" sequence.
        frame_index: Zero-based decoder index (default 0); bounded later-frame GIF/WebP selection.
        page_index: Explicit classic TIFF main-directory index (0–511); None keeps default behavior.
        coordinate_frame: "native" (default decoder raster) or explicit "display" (still JPEG/PNG/single-page classic TIFF).
        color_mode: "decoded" (default) or "icc-srgb" (still JPEG/8-bit PNG with matching RGB/gray matrix ICC).
        table_text: False skips only the built-in table cell reader. General OCR may still run.
        crop: Optional normalized (x0, y0, x1, y1) in the analyzed source raster;
            the crop uses original pixels and returns crop-local evidence and source-region metadata.

    Returns:
        An :class:`ImageDescriptor` with one result per requested module.
    """
    return _extract_with_runner(path, modules=modules, enable_plugins=enable_plugins,
                                codes_backend=codes_backend, ocr_word_limit=ocr_word_limit,
                                ocr_word_extents=ocr_word_extents, frame_index=frame_index,
                                coordinate_frame=coordinate_frame, ocr_order=ocr_order,
                                color_mode=color_mode, page_index=page_index, crop=crop,
                                runner=extract_selected, table_text=table_text)


def _extract_with_runner(path, modules=None, enable_plugins=False, *, codes_backend="opencv",
                         ocr_word_limit=DEFAULT_OCR_WORD_LIMIT, ocr_word_extents=False, frame_index=0,
                         coordinate_frame="native", ocr_order="spatial", color_mode="decoded",
                         page_index=None, crop=None, runner, table_text=True):
    """Share ordinary validation and cropping with a private OCR-only runner."""
    validate_ocr_word_limit(ocr_word_limit)
    validate_ocr_word_extents(ocr_word_extents)
    validate_ocr_order(ocr_order)
    validate_frame_index(frame_index)
    validate_coordinate_frame(coordinate_frame, frame_index)
    validate_color_mode(color_mode, frame_index)
    validate_page_index(page_index, frame_index, coordinate_frame, color_mode)
    if crop is not None:
        from .crop_extraction import SourceError, extract_resolved, validate_crop
        crop = validate_crop(crop)
    registry = load_registry(enable_plugins=enable_plugins)
    selected = resolve_modules(registry, modules, codes_backend)
    runner = table_text_runner(runner, selected, table_text)
    if crop is not None:
        path = _path_string(path)
        try:
            return extract_resolved(path, path, selected, codes_backend, runner, crop=crop,
                                    ocr_word_limit=ocr_word_limit, ocr_word_extents=ocr_word_extents,
                                    frame_index=frame_index, coordinate_frame=coordinate_frame,
                                    ocr_order=ocr_order, color_mode=color_mode, page_index=page_index)
        except SourceError as exc:
            raise ValueError(str(exc)) from None
    return runner(path, selected, codes_backend, ocr_word_limit=ocr_word_limit,
                  ocr_word_extents=ocr_word_extents, frame_index=frame_index, coordinate_frame=coordinate_frame,
                  ocr_order=ocr_order, color_mode=color_mode, page_index=page_index)


class SelectionError(ValueError):
    """Invalid extraction options, independent of the image source."""


MAX_OCR_LANGUAGE_CHARS = 65
OCR_LANGUAGE_PATTERN = r"[a-z][a-z_]{0,31}(?:\+[a-z][a-z_]{0,31})?"


def validate_ocr_language(value: str | None) -> str | None:
    """Validate a bounded ordered flat Tesseract language choice before I/O."""
    if value is None:
        return None
    if (type(value) is not str or len(value) > MAX_OCR_LANGUAGE_CHARS
            or re.fullmatch(OCR_LANGUAGE_PATTERN, value) is None):
        raise SelectionError("ocr_language must be one or two flat lowercase language codes, e.g. hin or eng+tel")
    parts = value.split("+")
    if len(parts) != len(set(parts)) or any(code in {"osd", "equ"} for code in parts):
        raise SelectionError("ocr_language requires distinct text language codes; osd and equ are not text languages")
    return value


def validate_ocr_word_limit(value: int) -> None:
    if type(value) is not int or not DEFAULT_OCR_WORD_LIMIT <= value <= MAX_OCR_WORD_LIMIT:
        raise SelectionError(f"ocr_word_limit must be an integer from {DEFAULT_OCR_WORD_LIMIT} to {MAX_OCR_WORD_LIMIT}")


def validate_ocr_word_extents(value: bool) -> None:
    if type(value) is not bool:
        raise SelectionError("ocr_word_extents must be a boolean")


def validate_ocr_order(value: str) -> None:
    if type(value) is not str or value not in ("spatial", "engine"):
        raise SelectionError("ocr_order must be spatial or engine")


def validate_frame_index(value: int) -> None:
    if type(value) is not int or not 0 <= value <= MAX_FRAME_INDEX:
        raise SelectionError(f"frame_index must be an integer from 0 to {MAX_FRAME_INDEX}")


def validate_coordinate_frame(value: str, frame_index: int = 0) -> None:
    try:
        _validate_coordinate_frame(value, frame_index)
    except ValueError as exc:
        raise SelectionError(str(exc)) from exc


def validate_color_mode(value: str, frame_index: int = 0) -> None:
    try:
        _validate_color_mode(value, frame_index)
    except ValueError as exc:
        raise SelectionError(str(exc)) from exc


def validate_page_index(value, frame_index=0, coordinate_frame="native", color_mode="decoded") -> None:
    try:
        _validate_page_index(value, frame_index, coordinate_frame, color_mode)
    except ValueError as exc:
        raise SelectionError(str(exc)) from exc


def resolve_modules(registry: list, modules: Iterable[str] | None,
                    codes_backend: str) -> list:
    """Validate before any image I/O, including MCP source resolution."""
    if codes_backend not in codes.BACKENDS:
        raise SelectionError("codes_backend must be opencv or zxing")
    if modules is None:
        return [module for module in registry if module not in OPT_IN]
    if isinstance(modules, (str, bytes, Mapping)) or not isinstance(modules, Iterable):
        raise SelectionError("modules must be an iterable of module names")
    available = [m.NAME for m in registry]
    selected = set()
    for name in modules:
        if not isinstance(name, str) or not name.strip():
            raise SelectionError("expected a nonempty module name")
        name = name.strip()
        if name not in available:
            hint = " (layout is derived from ocr,regions)" if name == "layout" else ""
            raise SelectionError(f"unknown module(s): {name!r}{hint}. Available: {', '.join(available)}")
        selected.add(name)
    if not selected:
        raise SelectionError("select at least one module or omit modules for defaults")
    return [m for m in registry if m.NAME in selected]


def table_text_runner(runner, selected, table_text):
    """Validate table-only text control before source resolution."""
    if type(table_text) is not bool:
        raise SelectionError("table_text must be a boolean")
    if table_text:
        return runner
    if not any(module is tables for module in selected):
        raise SelectionError("table_text=False requires the built-in tables module")
    return partial(runner, table_text=False)


def _path_string(path):
    # Resolve the path protocol once before I/O, not the filesystem path:
    # selected frames/pages may open or stat it more than once. The same
    # lexical string must identify the decoded file and serialize as source.
    path = fspath(path)
    if not isinstance(path, str):
        raise TypeError("path must be a string or a str-backed PathLike")
    # Avoid a str subclass's overridden __str__ in text rendering; retain
    # the underlying string without expanding or resolving any path.
    path = str.__str__(path)
    return path


def extract_selected(path: str | PathLike[str], selected: list, codes_backend: str, *,
                     ocr_word_limit: int = DEFAULT_OCR_WORD_LIMIT,
                     ocr_word_extents: bool = False, frame_index: int = 0,
                     coordinate_frame: str = "native", ocr_order: str = "spatial", color_mode: str = "decoded",
                     page_index: int | None = None, ocr_language: str | None = None,
                     table_text: bool = True) -> ImageDescriptor:
    """Run a validated selection in registry order without rediscovering plugins."""
    validate_ocr_word_limit(ocr_word_limit)
    validate_ocr_word_extents(ocr_word_extents)
    validate_ocr_order(ocr_order)
    validate_frame_index(frame_index)
    validate_coordinate_frame(coordinate_frame, frame_index)
    validate_color_mode(color_mode, frame_index)
    validate_page_index(page_index, frame_index, coordinate_frame, color_mode)
    ocr_language = validate_ocr_language(ocr_language)
    only_ocr = len(selected) == 1 and selected[0] is ocr
    if ocr_language is not None and not only_ocr:
        raise SelectionError("ocr_language is supported only for the built-in known-text OCR path")
    path = _path_string(path)
    if only_ocr:
        # The built-in OCR module never uses the downscaled working arrays.
        # Identity, not the module name, prevents a plugin receiving this view.
        ctx = _load_ocr_context(path, frame_index=frame_index, coordinate_frame=coordinate_frame,
                                color_mode=color_mode, page_index=page_index)
        ctx.ocr_language = ocr_language
    else:
        ctx = load_context(path, composite_alpha=True, frame_index=frame_index, coordinate_frame=coordinate_frame,
                           color_mode=color_mode, page_index=page_index)
    ctx.codes_backend = codes_backend
    ctx.ocr_word_limit = ocr_word_limit
    ctx.ocr_word_extents = ocr_word_extents
    ctx.ocr_order = ocr_order
    results = [_run_module(module, ctx, table_text=table_text) for module in selected]

    # Derived cross-module section: link OCR text to the regions it sits in.
    # Built after the modules so it never affects their independence; absent
    # when either side is unavailable or empty.
    linked = layout.build(results, ctx.layout_region_masks, spatial_line_boxes=ctx.ocr_spatial_line_boxes)
    if linked is not None:
        anchor = next(
            (i for i, r in enumerate(results) if r.name == "regions"), None)
        if anchor is None:
            results.append(linked)
        else:
            results.insert(anchor + 1, linked)

    return ImageDescriptor(
        source=path,
        width=ctx.width,
        height=ctx.height,
        results=results,
        image_view=ctx.image_view,
        source_orientation=ctx.source_orientation,
        source_frame=ctx.source_frame,
        source_page=ctx.source_page,
        color_view=ctx.color_view,
    )


def _run_module(module, ctx, *, table_text=True) -> ModuleResult:
    try:
        data = (module.run(ctx, table_text=False) if module is tables and not table_text
                else module.run(ctx))
        return ModuleResult(
            name=module.NAME,
            title=module.TITLE,
            available=True,
            data=data,
            render=module.render,
        )
    except ModuleUnavailable as exc:
        return ModuleResult(
            name=module.NAME, title=module.TITLE,
            available=False, note=str(exc),
        )
    except Exception as exc:  # defensive: never let one module break extraction
        return ModuleResult(
            name=module.NAME, title=module.TITLE,
            available=False, note=f"error: {exc}",
        )
