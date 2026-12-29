"""Only the built-in OCR-only route can skip the unused working raster."""
import inspect
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image, UnidentifiedImageError

from blindsight import context, extract, locate_text, locate_text_batch, extractor
from blindsight.modules import ocr
from blindsight.mcp_server import _tool_read_text

ROOT = Path(__file__).resolve().parents[1]


def fake_reader(monkeypatch):
    monkeypatch.setattr(ocr, "pytesseract", SimpleNamespace(TesseractNotFoundError=OSError))
    monkeypatch.setattr(ocr, "_extract_words", lambda image: [
        dict(text="Anchor", conf=98, left=20, top=10, width=20, height=10, line=(1, 1, 1))])


def test_public_context_signature_and_unchanged_working_raster(tmp_path):
    params = inspect.signature(context.load_context).parameters
    assert list(params) == ["path", "max_side", "composite_alpha", "frame_index",
                            "coordinate_frame", "color_mode", "page_index"]
    assert params["path"].kind is inspect.Parameter.POSITIONAL_OR_KEYWORD
    assert params["max_side"].default == 1600
    assert all(params[n].kind is inspect.Parameter.KEYWORD_ONLY for n in list(params)[2:])
    assert [params[n].default for n in list(params)[2:]] == [False, 0, "native", "decoded", None]
    a = np.resize(np.array([[0, 72, 24], [0, 78, 151]], dtype=np.uint8), (1801, 701, 3))
    path = tmp_path / "large.png"
    Image.fromarray(a).save(path)
    expected = np.asarray(Image.fromarray(a).resize((39, 100), Image.LANCZOS))
    c = context.load_context(str(path), 100, composite_alpha=True)
    assert type(c) is context.ImageContext
    assert (c.width, c.height) == (701, 1801)
    np.testing.assert_array_equal(c.rgb, expected)
    np.testing.assert_array_equal(c.gray, np.dot(expected, [.299, .587, .114]).astype(np.uint8))
    np.testing.assert_array_equal(c.bgr, expected[..., ::-1])
    np.testing.assert_array_equal(np.asarray(c.visual_pil), a)
    minimal = context._load_ocr_context(str(path))
    assert type(minimal) is context._OCRContext
    assert not hasattr(minimal, "rgb") and not hasattr(minimal, "gray") and not hasattr(minimal, "bgr")
    assert (minimal.width, minimal.height) == (c.width, c.height)
    np.testing.assert_array_equal(np.asarray(minimal.visual_pil), a)


def test_only_builtin_ocr_avoids_working_resize_and_luma(monkeypatch, tmp_path):
    path = tmp_path / "large.png"
    Image.new("RGB", (1701, 70), "white").save(path)
    fake_reader(monkeypatch)
    seen = []
    read = ocr.run
    def observe(ctx):
        seen.append(type(ctx))
        return read(ctx)
    monkeypatch.setattr(ocr, "run", observe)
    calls = []
    original = Image.Image.resize
    luma = context._luma8

    def resize(self, size, *args, **kwargs):
        calls.append(("resize", size))
        return original(self, size, *args, **kwargs)

    def gray(rgb):
        calls.append(("luma", rgb.shape))
        return luma(rgb)

    monkeypatch.setattr(Image.Image, "resize", resize)
    monkeypatch.setattr(context, "_luma8", gray)
    single = locate_text(path, "Anchor")
    batch = locate_text_batch(path, ["Anchor", "missing"])
    assert batch["results"][0] == single
    assert extract(path, modules=["ocr"]).get("ocr").data["text"] == "Anchor"
    assert seen == [context._OCRContext] * 3
    assert not calls

    # A genuinely mixed selection receives exactly the full old context.
    mixed = extract(path, modules=["stats", "ocr"])
    assert mixed.get("stats").available and mixed.get("ocr").available
    assert seen[-1] is context.ImageContext
    assert calls == [("resize", (1600, 66)), ("luma", (66, 1600, 3))]
    # The public MCP read_text tool selects OCR + tables, not just OCR.
    calls.clear()
    assert "Anchor" in _tool_read_text({"source": str(path)})
    assert seen[-1] is context.ImageContext and [x[0] for x in calls] == ["resize", "luma"]


def test_lookalike_module_and_actual_plugins_receive_complete_context(monkeypatch, tmp_path):
    path = tmp_path / "plugin.png"
    Image.new("RGB", (20, 20), "white").save(path)
    fake_reader(monkeypatch)

    class Reader:
        NAME = "ocr"
        TITLE = "Not the built-in"
        @staticmethod
        def run(ctx):
            assert type(ctx) is context.ImageContext
            return {"line_boxes": [], "word_boxes": [], "value": int(ctx.gray[0, 0])}
        @staticmethod
        def render(data):
            return []

    # Exercise the internal selector contract too: registry name collision
    # normally rejects this module before extract_selected.
    expected = int(context.load_context(str(path), composite_alpha=True).gray[0, 0])
    other = extractor.extract_selected(path, [Reader], "opencv")
    assert other.get("ocr").available and other.get("ocr").data["value"] == expected

    class Plugin(Reader):
        NAME = "gray_plugin"

    class Entry:
        name = "gray"
        def load(self):
            return Plugin

    monkeypatch.setattr("blindsight.plugins.entry_points", lambda *, group: [Entry()])
    only = extract(path, modules=["gray_plugin"], enable_plugins=True)
    mixed = extract(path, modules=["ocr", "gray_plugin"], enable_plugins=True)
    default = extract(path, enable_plugins=True)
    for d in (only, mixed, default):
        assert d.get("gray_plugin").available and d.get("gray_plugin").data["value"] == expected
    assert mixed.get("ocr").available and default.get("ocr").available


@pytest.mark.parametrize("name,options", [
    ("display-coordinates/order-encoded.jpg", {"coordinate_frame": "display"}),
    ("animation-frames/status.gif", {"frame_index": 2}),
    ("icc-color/swapped.png", {"color_mode": "icc-srgb"}),
])
def test_minimal_and_complete_source_metadata_match_actual_selectors(name, options):
    path = str(ROOT / "examples" / name)
    full = context.load_context(path, composite_alpha=True, **options)
    minimal = context._load_ocr_context(path, **options)
    for attr in ("path", "width", "height", "image_view", "source_orientation",
                 "source_frame", "source_page", "color_view"):
        assert getattr(full, attr) == getattr(minimal, attr)
    assert full.visual_pil.mode == minimal.visual_pil.mode
    assert full.visual_pil.tobytes() == minimal.visual_pil.tobytes()
    assert full.pil.info == minimal.pil.info


def test_minimal_context_tiff_alpha_crop_metadata_and_unavailable(monkeypatch, tmp_path):
    tif = tmp_path / "pages.tif"
    Image.new("RGB", (80, 40), "white").save(
        tif, save_all=True, append_images=[Image.new("RGB", (91, 41), "red")], compression="raw")
    rgba = tmp_path / "alpha.png"
    im = Image.new("RGBA", (80, 40), (255, 0, 0, 0))
    im.putpixel((10, 10), (10, 20, 30, 128))
    im.save(rgba)
    for path, opts in ((tif, {"page_index": 1}), (rgba, {})):
        full = context.load_context(str(path), composite_alpha=True, **opts)
        minimal = context._load_ocr_context(str(path), **opts)
        assert full.source_page == minimal.source_page and full.image_view == minimal.image_view
        assert full.visual_pil.tobytes() == minimal.visual_pil.tobytes()
        monkeypatch.setattr(ocr, "pytesseract", None)
        candidate = extract(path, modules=["ocr"], crop=(0, 0, .5, 1), **opts)
        # Force complete route for the same selectors without changing modules.
        def old(path, **kw):
            return context.load_context(path, composite_alpha=True, **kw)
        with monkeypatch.context() as m:
            m.setattr(extractor, "_load_ocr_context", old)
            baseline = extract(path, modules=["ocr"], crop=(0, 0, .5, 1), **opts)
        assert candidate.to_json() == baseline.to_json()
        assert candidate.to_text() == baseline.to_text()
        assert not candidate.get("ocr").available


def test_minimal_context_preserves_recovery_and_error(monkeypatch, tmp_path):
    path = tmp_path / "recovery.png"
    Image.new("RGB", (80, 40), "white").save(path)
    fake_reader(monkeypatch)
    calls = []
    def read(image):
        calls.append(image.size)
        return [dict(text="Anchor", conf=30 if len(calls) == 1 else 98,
                     left=20, top=10, width=20, height=10, line=(1, 1, 1))]
    monkeypatch.setattr(ocr, "_extract_words", read)
    monkeypatch.setattr(ocr, "_candidates", lambda gray: iter([
        ("binarized", Image.new("RGB", (160, 80)), lambda x, y: (x / 2, y / 2))]))
    candidate = locate_text_batch(path, ["Anchor", "missing"])
    assert calls == [(80, 40), (160, 80)]
    calls.clear()
    with monkeypatch.context() as m:
        m.setattr(extractor, "_load_ocr_context", lambda p, **opts: context.load_context(p, composite_alpha=True, **opts))
        baseline = locate_text_batch(path, ["Anchor", "missing"])
    assert candidate == baseline and calls == [(80, 40), (160, 80)]
    missing = tmp_path / "bad.png"
    missing.write_bytes(b"not an image")
    with pytest.raises(UnidentifiedImageError) as a:
        context.load_context(str(missing), composite_alpha=True)
    with pytest.raises(type(a.value)) as b:
        context._load_ocr_context(str(missing))
    assert str(a.value) == str(b.value)


def test_ocr_only_does_not_bypass_size_warning_and_refusal(monkeypatch, tmp_path):
    path = tmp_path / "oversize.png"
    Image.new("RGB", (15, 10), "white").save(path)
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 100)
    with pytest.warns(Image.DecompressionBombWarning) as full_warning:
        with pytest.raises(ValueError, match="exceeds 100 pixels") as full_error:
            context.load_context(str(path), composite_alpha=True)
    with pytest.warns(Image.DecompressionBombWarning) as ocr_warning:
        with pytest.raises(ValueError, match="exceeds 100 pixels") as ocr_error:
            context._load_ocr_context(str(path))
    assert str(full_error.value) == str(ocr_error.value)
    assert [str(x.message) for x in full_warning] == [str(x.message) for x in ocr_warning]
