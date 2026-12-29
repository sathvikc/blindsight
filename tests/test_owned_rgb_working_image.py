"""The extraction working copy is a snapshot, not an alias of the decoder."""
from io import BytesIO
from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image, ImageFile

from blindsight import extract, plugins
from blindsight.context import ImageContext, load_context


def _source(tmp_path, format, size):
    w, h = size
    y, x = np.indices((h, w), dtype=np.int32)
    a = np.stack(((x * 13 + y * 7) % 256, (y * 19 + x) % 256, (x * 3 + y * 17) % 256), axis=-1).astype(np.uint8)
    p = tmp_path / ("source." + ("jpg" if format == "JPEG" else "png"))
    Image.fromarray(a).save(p, format=format)
    return p


@pytest.mark.parametrize("format", ["JPEG", "PNG"])
@pytest.mark.parametrize("size,max_side", [((321, 241), 1600), ((1601, 1201), 1600), ((31, 17), 1)])
def test_native_rgb_snapshot_no_full_copy(tmp_path, monkeypatch, format, size, max_side):
    path = _source(tmp_path, format, size)
    with Image.open(path) as source:
        old_rgb = source.convert("RGB")
        if max(size) > max_side:
            scale = max_side / max(size)
            old_rgb = old_rgb.resize(tuple(max(1, round(s * scale)) for s in size), Image.Resampling.LANCZOS)
        expected = np.asarray(old_rgb)
        expected_gray = np.dot(expected[..., :3], [0.299, 0.587, 0.114]).astype(np.uint8)
        original_type = type(source)
        original_info = source.info.copy()
        original_exif = dict(source.getexif())
    copies = []
    original_copy = Image.Image.copy
    def witness(self):
        copies.append((type(self), self.size))
        return original_copy(self)
    monkeypatch.setattr(Image.Image, "copy", witness)
    ctx = load_context(str(path), max_side=max_side, composite_alpha=True)
    assert (original_type, size) not in copies
    assert type(ctx.pil) is original_type and ctx.pil.format == format and ctx.pil.filename == str(path)
    assert ctx.pil.info == original_info and dict(ctx.pil.getexif()) == original_exif
    assert ctx.visual_pil is ctx.pil and ctx.width == size[0] and ctx.height == size[1]
    assert np.array_equal(ctx.rgb, expected) and np.array_equal(ctx.gray, expected_gray)
    assert isinstance(ctx.rgb.base, bytes) and not ctx.rgb.flags.writeable and ctx.gray.flags.writeable
    pixel = ctx.pil.getpixel((0, 0))
    ctx.visual_pil.putpixel((0, 0), tuple(255 - c for c in pixel))
    assert np.array_equal(ctx.rgb, expected) and np.array_equal(ctx.gray, expected_gray)
    ctx.pil.close()
    assert np.array_equal(ctx.rgb, expected) and np.array_equal(ctx.gray, expected_gray)


@pytest.mark.parametrize("format", ["JPEG", "PNG"])
def test_existing_pairwise_conversion_preserved(tmp_path, monkeypatch, format):
    path = _source(tmp_path, format, (41, 31))
    with Image.open(path) as source:
        expected = np.asarray(source.convert("RGB"))
        decoder = type(source)
    calls = []
    copy = Image.Image.copy
    def w(self):
        calls.append((type(self), self.size))
        return copy(self)
    monkeypatch.setattr(Image.Image, "copy", w)
    ctx = load_context(str(path))
    assert (decoder, (41, 31)) in calls
    assert np.array_equal(ctx.rgb, expected)


@pytest.mark.parametrize("format", ["JPEG", "PNG"])
def test_caller_stream_and_original_object_lifetime(tmp_path, format):
    path = _source(tmp_path, format, (41, 31))
    # The public context loader has historically accepted streams as Pillow does.
    baseline_stream = BytesIO(path.read_bytes())
    with Image.open(baseline_stream) as im:
        im.load()
        pos = baseline_stream.tell()
        expected = np.asarray(im.convert("RGB"))
    stream = BytesIO(path.read_bytes())
    ctx = load_context(stream, composite_alpha=True)
    assert not stream.closed and stream.tell() == pos
    assert ctx.visual_pil is ctx.pil
    assert ctx.pil.fp is None
    assert np.array_equal(ctx.rgb, expected)
    ctx.pil.close()
    assert np.array_equal(ctx.rgb, expected)
    with pytest.raises(TypeError):
        extract(Image.new("RGB", (2, 2)))


def test_real_plugin_contract_mutation_keeps_independent_working_arrays(tmp_path, monkeypatch):
    path = _source(tmp_path, "PNG", (41, 31))
    def run(ctx):
        assert isinstance(ctx, ImageContext)
        assert ctx.visual_pil is ctx.pil
        rgb, gray = ctx.rgb.copy(), ctx.gray.copy()
        initial = ctx.pil.getpixel((0, 0))
        changed = tuple(255 - v for v in initial)
        ctx.visual_pil.putpixel((0, 0), changed)
        assert ctx.pil.getpixel((0, 0)) == changed
        assert np.array_equal(ctx.rgb, rgb) and np.array_equal(ctx.gray, gray)
        ctx.gray[0, 0] = 255 - int(gray[0, 0])
        assert np.array_equal(ctx.rgb, rgb) and ctx.visual_pil.getpixel((0, 0)) == changed
        return {"independent": True}
    obj = SimpleNamespace(NAME="ownership_probe", TITLE="Ownership", run=run, render=lambda data: ["independent"])
    ep = SimpleNamespace(name="ownership_probe", load=lambda: obj)
    monkeypatch.setattr(plugins, "entry_points", lambda **kw: [ep])
    d = extract(path, modules=["stats", "ownership_probe"], enable_plugins=True)
    assert d.get("ownership_probe").available
    assert d.get("ownership_probe").data == {"independent": True}


def test_custom_decoder_override_is_not_optimized(tmp_path, monkeypatch):
    # A real Pillow decoder class has a conversion side effect. An exact
    # type check is important: a mode-only optimization would discard it.
    class CustomRGB(ImageFile.ImageFile):
        format = "BLINDSIGHT_TEST_RGB"
        format_description = "Test decoder"
        def _open(self):
            if self.fp.read(5) != b"PROBE":
                raise SyntaxError("probe signature")
            self._mode = "RGB"
            self._size = (2, 2)
            self.tile = [("raw", (0, 0, 2, 2), 5, ("RGB", 0, 1))]
        def convert(self, mode=None, *args, **kwargs):
            converted = super().convert(mode, *args, **kwargs)
            converted.putpixel((0, 0), (0, 255, 0))
            return converted
    # Copy registry containers rather than leaking a test decoder globally.
    Image.init()
    monkeypatch.setattr(Image, "ID", list(Image.ID))
    monkeypatch.setattr(Image, "OPEN", dict(Image.OPEN))
    Image.register_open(CustomRGB.format, CustomRGB, lambda p: p.startswith(b"PROBE"))
    path = tmp_path / "custom.probe"
    path.write_bytes(b"PROBE" + bytes([255, 0, 0] * 4))
    ctx = load_context(str(path), composite_alpha=True)
    assert isinstance(ctx.pil, CustomRGB) and ctx.pil.getpixel((0, 0)) == (255, 0, 0)
    assert ctx.rgb[0, 0].tolist() == [0, 255, 0]


def test_rgb_transparency_key_still_composites(tmp_path):
    path = tmp_path / "key.png"
    im = Image.new("RGB", (7, 5), (30, 50, 80))
    im.putpixel((1, 1), (1, 2, 3))
    im.save(path, transparency=(1, 2, 3))
    ctx = load_context(str(path), composite_alpha=True)
    assert ctx.image_view["alpha_zero_pixels"] == 1
    assert ctx.visual_pil is not ctx.pil
    assert ctx.rgb[1, 1].tolist() == [255, 255, 255]
    assert ctx.pil.getpixel((1, 1)) == (1, 2, 3)


def test_opaque_rgb_transparency_key_retains_native_snapshot(tmp_path):
    path = tmp_path / "unused-key.png"
    im = Image.new("RGB", (11, 9), (30, 50, 80))
    im.save(path, transparency=(1, 2, 3))
    ctx = load_context(str(path), composite_alpha=True)
    assert ctx.image_view is None and ctx.visual_pil is ctx.pil
    assert ctx.pil.info["transparency"] == (1, 2, 3)
    assert np.array_equal(ctx.rgb, np.asarray(im))
