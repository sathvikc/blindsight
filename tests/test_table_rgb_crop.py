"""The table reader copies only a fresh native RGB ROI, not its whole source."""
from io import BytesIO
from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image, ImageCms

from blindsight.context import load_context
from blindsight.modules import tables
from test_tables import _ruled_table


@pytest.mark.parametrize("fmt,mode", [("PNG", "RGB"), ("JPEG", "RGB"), ("PNG", "L"),
                                       ("PNG", "RGBA"), ("PNG", "P"), ("JPEG", "CMYK")])
def test_rgb_crop_exact_metadata_and_ownership(fmt, mode, monkeypatch):
    rng = np.random.default_rng(231)
    image = Image.fromarray(rng.integers(0, 256, (61, 83, 3), dtype=np.uint8)).convert(mode)
    exif = Image.Exif()
    exif[274] = 6
    stream = BytesIO()
    kwargs = {"dpi": (150, 300), "exif": exif.tobytes()}
    if mode == "RGB":
        kwargs["icc_profile"] = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    image.save(stream, fmt, **kwargs)
    stream.seek(0)
    original = Image.open(stream)
    original.load()
    native = original.tobytes()
    info = original.info.copy()
    position = stream.tell()
    convert = Image.Image.convert
    calls = []
    def witness(self, *args, **kwargs):
        calls.append(self)
        return convert(self, *args, **kwargs)
    monkeypatch.setattr(Image.Image, "convert", witness)
    for box in [(1, 2, 44, 38), (0, 0, 83, 61), (-3, -1, 15, 8), (2, 2, 2, 2)]:
        expected = original.convert("RGB").crop(box)
        calls.clear()
        actual = tables._rgb_crop(original, box)
        assert (type(actual), actual.mode, actual.format, actual.size, actual.info, actual.tobytes()) == (
            type(expected), expected.mode, expected.format, expected.size, expected.info, expected.tobytes())
        assert getattr(actual, "filename", None) == getattr(expected, "filename", None)
        assert len(calls) == (0 if mode == "RGB" else 1)
        if actual.width and actual.height:
            actual.putpixel((0, 0), (1, 2, 3))
        assert original.tobytes() == native and original.info == info
        assert not stream.closed and stream.tell() == position


def test_custom_conversion_fallback_preserves_override():
    class Custom(Image.Image):
        def convert(self, *args, **kwargs):
            result = super().convert(*args, **kwargs)
            result.putpixel((3, 4), (1, 2, 3))
            return result
    original = Image.new("RGB", (10, 10), "white")
    original.__class__ = Custom
    actual = tables._rgb_crop(original, (1, 2, 9, 9))
    assert actual.getpixel((2, 2)) == (1, 2, 3)
    assert original.getpixel((3, 4)) == (255, 255, 255)


def test_plain_rgb_still_uses_original_conversion(monkeypatch):
    image = Image.new("RGB", (30, 30), "white")
    orig = Image.Image.convert
    calls = []
    def convert(self, *a, **kw):
        calls.append(self)
        return orig(self, *a, **kw)
    monkeypatch.setattr(Image.Image, "convert", convert)
    assert tables._rgb_crop(image, (1, 2, 5, 7)).size == (4, 5)
    assert calls == [image]


@pytest.mark.parametrize("fmt", ["PNG", "JPEG"])
@pytest.mark.parametrize("failure", [False, True])
def test_table_reader_uses_exact_prepared_pixels_and_preserves_context(tmp_path, monkeypatch, fmt, failure):
    path = tmp_path / ("table.jpg" if fmt == "JPEG" else "table.png")
    _ruled_table([["A", "B"], ["C", "D"]]).convert("RGB").save(path, fmt)
    ctx = load_context(str(path), composite_alpha=True)
    native = ctx.visual_pil.tobytes()
    rgb, gray = ctx.rgb.tobytes(), ctx.gray.tobytes()
    calls = []
    def reader(image, **kwargs):
        calls.append((image.shape, image.tobytes(), kwargs))
        if failure:
            raise RuntimeError("reader failed")
        return {"text": ["one", "two"], "conf": [98, 90], "left": [10, 200],
                "top": [10, 70], "width": [4, 4], "height": [4, 4]}
    monkeypatch.setattr(tables, "pytesseract", SimpleNamespace(image_to_data=reader))
    monkeypatch.setattr(tables, "Output", SimpleNamespace(DICT="dict"))
    actual = tables.run(ctx)
    monkeypatch.setattr(tables, "_rgb_crop", lambda image, box: image.convert("RGB").crop(box))
    expected = tables.run(ctx)
    assert actual == expected and actual["count"] == 1
    assert len(calls) == 2 and calls[0] == calls[1]
    assert calls[0][2] == {"config": "--psm 6", "output_type": "dict", "timeout": 10}
    assert (actual["tables"][0]["cells"] is None) == failure
    assert ctx.visual_pil.tobytes() == native and ctx.rgb.tobytes() == rgb and ctx.gray.tobytes() == gray
    skipped = tables.run(ctx, table_text=False)
    assert skipped["cell_text_status"] == "not_requested" and len(calls) == 2
