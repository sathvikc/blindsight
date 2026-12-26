"""Experimental, lossy indexed-color grid; not an image interpretation."""

from __future__ import annotations

import json
import math
from typing import Any

import numpy as np
from PIL import Image

from ..colornames import accent_name
from ..context import ImageContext, ModuleUnavailable

NAME = "indexed_color"
TITLE = "Indexed color (experimental)"

# Fixed preset from the original visual-to-text research. Keeping this
# independent of model/tokenizer configuration makes the grid reproducible.
_MAX_SAMPLE_SIDE = 320
_MAX_CELLS = 475
_CODES = "abcdefghijkl"
_MAX_BODY_BYTES = 1650
_MAX_DATA_BYTES = 4096


def _grid_size(size: tuple[int, int]) -> tuple[int, int]:
    width, height = size
    ratio = width / height
    columns = min(_MAX_CELLS, max(1, round(math.sqrt(_MAX_CELLS * ratio))))
    rows = min(_MAX_CELLS // columns, max(1, round(columns / ratio)))
    return columns, rows


def _luma(rgb: tuple[int, int, int]) -> int:
    red, green, blue = rgb
    return 299 * red + 587 * green + 114 * blue


def run(ctx: ImageContext) -> dict[str, Any]:
    # Reuse the shared, bounded visual RGB raster. Alpha, coordinate frame,
    # ICC view and frame selection have already been resolved by the loader.
    sample = Image.fromarray(ctx.rgb)
    sample.thumbnail((_MAX_SAMPLE_SIDE, _MAX_SAMPLE_SIDE), Image.Resampling.LANCZOS)
    width, height = _grid_size(sample.size)
    cells = sample.resize((width, height), Image.Resampling.BOX)
    quantized = cells.quantize(colors=len(_CODES), method=Image.Quantize.MEDIANCUT,
                               kmeans=2, dither=Image.Dither.NONE)
    indices = np.asarray(quantized)
    flat = quantized.getpalette()
    if flat is None:
        raise ModuleUnavailable("indexed palette unavailable")
    rgbs = {int(i): tuple(flat[3 * i:3 * i + 3]) for i in np.unique(indices)}
    # Stable order from dark to light, then RGB and original palette index.
    order = sorted(rgbs, key=lambda i: (_luma(rgbs[i]), rgbs[i], i))
    codes = dict(zip(order, _CODES))
    palette = [
        {"code": codes[i], "hex": "#{:02x}{:02x}{:02x}".format(*rgbs[i]),
         "name": accent_name(rgbs[i])}
        for i in order
    ]
    grid = ["".join(codes[i] for i in row) for row in indices]
    data = {
        "experimental": True,
        "width": width,
        "height": height,
        "sample_size": list(sample.size),
        "palette": palette,
        "grid": grid,
    }
    # A whole, internally consistent grid or explicit unavailability. The
    # formatter independently applies a caller's complete-section budget.
    if (len("\n".join(render(data)).encode("ascii")) > _MAX_BODY_BYTES
            or len(json.dumps(data, ensure_ascii=True, separators=(",", ":")).encode("ascii")) > _MAX_DATA_BYTES):
        raise ModuleUnavailable("indexed color exceeded its fixed representation budget")
    return data


def render(data: dict[str, Any]) -> list[str]:
    legend = " ".join(f"{c['code']}={c['hex']}/{c['name']}" for c in data["palette"])
    return [f"Indexed RGB {data['width']}x{data['height']}; square cells. {legend}", *data["grid"]]
