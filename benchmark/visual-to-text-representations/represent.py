"""Deterministic offline text encoders for the frozen visual pilot."""

from __future__ import annotations

from dataclasses import dataclass
import json

import cv2
import numpy as np
from PIL import Image

from blindsight import extract
from blindsight.colornames import accent_name


ASCII_RAMP = "@%#*+=-:. "  # dark to light; the last cell can be a literal space
PALETTE_CODES = "abcdefghijkl"
MAX_GRID_CELLS = 760
MAX_COLOR_CELLS = 475
MAX_JSON_BYTES = 860
MAX_PAYLOAD_BYTES = 1650
CANNY_LOW, CANNY_HIGH = 45, 110
MODULES = ("stats", "colors", "regions", "structure", "shapes")


@dataclass(frozen=True)
class Art:
    header: str
    rows: tuple[str, ...]

    def text(self) -> str:
        return "\n".join((self.header, *self.rows))


def grid_size(size: tuple[int, int], cells: int, cell_height_over_width: int) -> tuple[int, int]:
    ratio = size[0] * cell_height_over_width / size[1]
    columns = min(cells, max(1, round((cells * ratio) ** 0.5)))
    rows = min(cells // columns, max(1, round(columns / ratio)))
    return columns, rows


def ascii_art(image: Image.Image) -> tuple[Art, float]:
    width, height = grid_size(image.size, MAX_GRID_CELLS, 2)
    reference = np.asarray(image.resize((width, height), Image.Resampling.BOX).convert("L"))
    last = len(ASCII_RAMP) - 1
    indices = (reference.astype(np.uint16) * last + 127) // 255
    rows = tuple("".join(ASCII_RAMP[i] for i in row) for row in indices)
    restored = np.rint(indices * (255 / last))
    error = float(np.abs(restored - reference).mean())
    return Art(f"Grayscale ASCII {width}x{height}; dark @ to light space; tall cells.", rows), error


def edge_art(image: Image.Image) -> tuple[Art, dict]:
    width, height = grid_size(image.size, MAX_GRID_CELLS, 2)
    # Work at near-square input samples, then pool 4x2 samples into each terminal cell.
    raster = image.resize((width * 2, height * 4), Image.Resampling.BOX).convert("L")
    blurred = cv2.GaussianBlur(np.asarray(raster), (3, 3), 0)
    edges = cv2.Canny(blurred, CANNY_LOW, CANNY_HIGH, L2gradient=True) != 0
    counts = edges.reshape(height, 4, width, 2).sum(axis=(1, 3))
    mask = counts >= 2
    rows = tuple("".join("#" if active else "." for active in row) for row in mask)
    # Cost of an exact row-run encoding of the same mask; excludes its legend.
    runs = []
    for y, row in enumerate(mask):
        switches = np.flatnonzero(np.diff(np.r_[False, row, False]))
        if switches.size:
            columns = ",".join(f"{a}-{b - 1}" if b - a > 1 else str(a)
                               for a, b in zip(switches[::2], switches[1::2]))
            runs.append(f"{y}:{columns}")
    count = int(edges.sum())
    retained = int(counts[mask].sum()) / count if count else None
    return Art(f"Edge grid {width}x{height}; # edge, . no recorded edge; tall cells.", rows), {
        "edge_pixels_at_working_scale": count,
        "edge_pixel_retention_fraction": None if retained is None else round(retained, 4),
        "occupied_cell_fraction": round(float(mask.mean()), 4),
        "same_mask_row_run_bytes_before_legend": len("\n".join(runs)),
    }


def decode_palette(rows: tuple[str, ...], palette: dict[str, tuple[int, ...]]) -> np.ndarray:
    return np.array([[palette[char] for char in row] for row in rows], dtype=np.uint8)


def palette_grid(image: Image.Image) -> tuple[Art, float]:
    width, height = grid_size(image.size, MAX_COLOR_CELLS, 1)
    sampled = image.resize((width, height), Image.Resampling.BOX)
    quantized = sampled.quantize(colors=len(PALETTE_CODES), method=Image.Quantize.MEDIANCUT,
                                kmeans=2, dither=Image.Dither.NONE)
    flat_palette = quantized.getpalette()
    indices = np.asarray(quantized)
    colors = {int(i): tuple(flat_palette[3 * i:3 * i + 3]) for i in np.unique(indices)}
    # Stable order from dark to light with RGB and original index as tie-breakers.
    ordered = sorted(colors, key=lambda i: (luma(colors[i]), colors[i], i))
    codes = dict(zip(ordered, PALETTE_CODES))
    palette = {code: colors[i] for i, code in codes.items()}
    rows = tuple("".join(codes[i] for i in row) for row in indices)
    items = " ".join(f"{code}=#{r:02x}{g:02x}{b:02x}/{accent_name((r, g, b))}"
                     for code, (r, g, b) in palette.items())
    restored = decode_palette(rows, palette)
    if not np.array_equal(restored, np.asarray(quantized.convert("RGB"))):
        raise ValueError("palette round trip disagrees with Pillow")
    error = float(np.abs(restored.astype(np.int16) - np.asarray(sampled)).mean())
    return Art(f"Indexed RGB {width}x{height}; square cells. {items}", rows), error


def luma(rgb: tuple[int, ...]) -> int:
    red, green, blue = rgb
    return 299 * red + 587 * green + 114 * blue


def compact_json(value) -> str:
    return json.dumps(value, ensure_ascii=True, separators=(",", ":"), allow_nan=False)


def structured_json(path: str) -> tuple[str, int]:
    """Project existing measurements into one fixed envelope used in both arms."""
    native = extract(path, modules=MODULES).to_json()
    modules = native["modules"]
    for name in MODULES:
        if not modules[name]["available"]:
            raise ValueError(f"comparator module {name} unavailable for a frozen input")
    stats, colors, regions, structure, shapes = (modules[name]["data"] for name in MODULES)
    evidence = {
        "size": [native["width"], native["height"]],
        "brightness": stats["brightness"],
        "contrast": stats["contrast"],
        "gray": colors["grayscale"],
        "color3x3": [[color["name"] for color in row] for row in colors["grid"]],
        "dominant": [[c["name"], c["hex"]] for c in colors["dominant"][:3]],
        "accents": [[c["name"], c["hex"]] for c in colors["accent"][:2]],
        "edge_ratio": structure["edge_ratio"],
        "lines": [name for name, found in structure["lines"].items() if found],
        "shape_count": shapes["count"],
        "shapes_kind_size_position": [
            [item["shape"], item["size"], item["position"]] for item in shapes["shapes"][:2]
        ],
        "region_count": regions["count"],
        "regions_color_xyxy_area_pct": [],
    }
    kept = evidence["regions_color_xyxy_area_pct"]
    # Whole records only, preserving the extractor's returned order.
    for region in regions["regions"][:8]:
        kept.append([region["name"], *[round(v * 100) for v in region["bbox"]],
                     round(region["area_frac"] * 100)])
        if len(compact_json(evidence)) > MAX_JSON_BYTES:
            kept.pop()
            break
    payload = compact_json(evidence)
    if len(payload) > MAX_JSON_BYTES:
        raise ValueError("fixed JSON fields exceeded the pilot budget")
    del native["source"]
    return payload, len(compact_json(native).encode("utf-8"))
