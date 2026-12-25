"""Color grids contain only nonempty measured cells, even for tiny rasters."""
from __future__ import annotations

import numpy as np
import pytest
from PIL import Image

from blindsight import extract
from blindsight.colornames import nearest_name, to_hex
from blindsight.context import load_context
from blindsight.modules import colors


_SWATCHES = [(255, 0, 0), (0, 255, 0), (0, 0, 255),
             (255, 255, 0), (255, 0, 255), (0, 255, 255),
             (0, 0, 0), (255, 255, 255), (128, 128, 128)]


def _swatch_grid(w, h, columns, rows):
    # Independently define the intended partition: every source pixel belongs
    # to one contiguous interval with floor(i*size/count) boundaries.
    pixels = np.empty((h, w, 3), dtype=np.uint8)
    expected = []
    for r in range(rows):
        row = []
        for c in range(columns):
            color = _SWATCHES[r * columns + c]
            pixels[r*h//rows:(r+1)*h//rows, c*w//columns:(c+1)*w//columns] = color
            row.append({"hex": to_hex(color), "name": nearest_name(color)})
        expected.append(row)
    return pixels, expected


@pytest.mark.parametrize("w,h,columns,rows,labels", [
    (1, 137, 1, 3, ("T", "M", "B")),
    (2, 137, 2, 3, ("TL", "TR", "ML", "MR", "BL", "BR")),
    (137, 1, 3, 1, ("L", "C", "R")),
    (137, 2, 3, 2, ("TL", "TC", "TR", "BL", "BC", "BR")),
    (1, 1, 1, 1, ("ALL",)),
    (1, 2, 1, 2, ("T", "B")),
    (2, 1, 2, 1, ("L", "R")),
    (2, 2, 2, 2, ("TL", "TR", "BL", "BR")),
    (3, 3, 3, 3, ("TL", "TC", "TR", "ML", "MC", "MR", "BL", "BC", "BR")),
    (11, 10, 3, 3, ("TL", "TC", "TR", "ML", "MC", "MR", "BL", "BC", "BR")),
])
def test_color_grid_exact_swatches(tmp_path, w, h, columns, rows, labels):
    pixels, expected = _swatch_grid(w, h, columns, rows)
    path = tmp_path / "swatches.png"
    Image.fromarray(pixels).save(path)
    desc = extract(str(path), modules=["stats", "colors"])
    result = desc.to_json()["modules"]["colors"]
    assert result["available"], result["note"]
    assert result["data"]["grid"] == expected
    assert result["data"]["dominant"]
    assert isinstance(result["data"]["grayscale"], bool)
    assert desc.get("stats").available
    grid_lines = colors.render(result["data"])
    header = "grid:" if rows == columns == 3 else f"grid ({rows}x{columns}, rows x columns):"
    start = grid_lines.index(header)
    flat = [cell for row in expected for cell in row]
    fields = [f"{label}:{cell['name']}" for label, cell in zip(labels, flat)]
    assert grid_lines[start+1:start+1+rows] == [
        "  " + "  ".join(fields[i:i+columns]) for i in range(0, len(fields), columns)
    ]
    assert header in desc.to_text()


@pytest.mark.parametrize("w,h", [(1, 1), (1, 5), (2, 5), (5, 1), (5, 2), (3, 3), (7, 11)])
def test_cells_partition_pixels_without_duplication(monkeypatch, w, h):
    pixels = np.arange(w*h*3, dtype=np.uint8).reshape(h, w, 3)
    observed = []

    def measure(cell):
        assert cell.size > 0
        observed.extend(map(tuple, cell.reshape(-1, 3)))
        return (0, 0, 0)

    monkeypatch.setattr(colors, "_cell_dominant", measure)
    grid = colors._grid(pixels)
    assert len(grid) == min(h, 3)
    assert all(len(row) == min(w, 3) for row in grid)
    assert sorted(observed) == sorted(map(tuple, pixels.reshape(-1, 3)))


@pytest.mark.parametrize("w,h,expected_shape", [
    (3, 4800, (3, 1)), (6, 4800, (3, 2)),
    (4800, 3, (1, 3)), (4800, 6, (2, 3)),
])
def test_downsampled_thin_working_image(tmp_path, w, h, expected_shape):
    path = tmp_path / "downsample.png"
    Image.new("RGB", (w, h), (20, 40, 60)).save(path)
    ctx = load_context(str(path))
    assert (min(ctx.rgb.shape[0], 3), min(ctx.rgb.shape[1], 3)) == expected_shape
    desc = extract(str(path), modules=["stats", "colors"])
    assert (desc.width, desc.height) == (w, h)
    clr = desc.get("colors")
    assert clr.available, clr.note
    grid = clr.data["grid"]
    assert len(grid) == expected_shape[0]
    assert all(len(row) == expected_shape[1] for row in grid)
    assert all(cell["hex"] == "#14283C" for row in grid for cell in row)


@pytest.mark.parametrize("mode,fill,extension", [
    ("1", 1, "png"), ("L", 70, "png"), ("P", 1, "png"),
    ("RGBA", (20, 40, 60, 0), "png"), ("CMYK", (0, 100, 0, 0), "tiff"),
])
def test_tiny_decoded_input_modes(tmp_path, mode, fill, extension):
    img = Image.new(mode, (2, 1), fill)
    if mode == "P":
        img.putpalette([0, 0, 0, 255, 0, 0] + [0]*762)
    path = tmp_path / f"mode.{extension}"
    img.save(path)
    with Image.open(path) as decoded:
        expected = "#FFFFFF" if mode == "RGBA" else to_hex(decoded.convert("RGB").getpixel((0, 0)))
    result = extract(str(path), modules=["colors"]).get("colors")
    assert result.available, result.note
    assert [[cell["hex"] for cell in row] for row in result.data["grid"]] == [[expected, expected]]
