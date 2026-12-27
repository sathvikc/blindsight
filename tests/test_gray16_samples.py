"""Still unsigned PNG16 gray sample reduction, not ICC or scene luminance."""
import struct
import zlib

import numpy as np
from PIL import Image
import pytest

from blindsight.context import load_context
from blindsight import extract
from blindsight.mcp_server import _extract_from_source


def chunk(tag, data):
    return (struct.pack(">I", len(data)) + tag + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff))


def write_png(path, samples, *, interlace=False, before=(), after=(), color_type=0):
    """Literal CRC-correct test fixture; Pillow remains the only runtime decoder."""
    h, w = samples.shape[:2]
    passes = [(0, 0, 1, 1)] if not interlace else [
        (0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4),
        (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2)]
    raw = b"".join(b"\0" + row.astype(">u2").tobytes()
                   for x, y, dx, dy in passes for row in samples[y::dy, x::dx]
                   if len(row))
    ihdr = struct.pack(">IIBBBBB", w, h, 16, color_type, 0, 0, int(interlace))
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
                     + b"".join(chunk(*x) for x in before)
                     + chunk(b"IDAT", zlib.compress(raw))
                     + b"".join(chunk(*x) for x in after)
                     + chunk(b"IEND", b""))


def sample_proxy(samples):
    return np.repeat(((samples.astype(np.uint32) * 255 + 32767) // 65535
                      ).astype(np.uint8)[..., None], 3, axis=-1)


@pytest.mark.parametrize("interlace", [False, True])
def test_all_65536_samples_full_raster_and_working_resize(tmp_path, interlace):
    src = tmp_path / "gray16.png"
    samples = np.arange(65536, dtype=np.uint16).reshape(256, 256)
    write_png(src, samples, interlace=interlace)
    ref = sample_proxy(samples)
    for max_side in (256, 113):
        ctx = load_context(str(src), max_side=max_side, composite_alpha=True)
        with ctx.pil:
            np.testing.assert_array_equal(np.asarray(ctx.pil), samples)
            np.testing.assert_array_equal(np.asarray(ctx.visual_pil), ref)
            assert ctx.visual_pil.mode == "RGB"
            assert ctx.image_view is None
            assert ctx.source_frame is None
            assert ctx.pil.format == "PNG"
            want = Image.fromarray(ref)
            if max_side < 256:
                want = want.resize((max_side, max_side), Image.Resampling.LANCZOS)
            np.testing.assert_array_equal(ctx.rgb, np.asarray(want))
    old = load_context(str(src))
    with old.pil:
        assert old.visual_pil is old.pil
        np.testing.assert_array_equal(old.rgb, np.asarray(old.pil.convert("RGB")))


@pytest.mark.parametrize("code", range(1, 9))
def test_gray16_native_and_display_crop_match_static_proxy(tmp_path, code):
    src = tmp_path / "gray16.png"
    samples = np.arange(16 * 11, dtype=np.uint16).reshape(11, 16) * 341
    exif = (b"II*\0" + struct.pack("<I", 8) + struct.pack("<H", 1)
            + struct.pack("<HHI", 274, 3, 1) + struct.pack("<H", code) + b"\0" * 6)
    write_png(src, samples, before=[(b"eXIf", exif)])
    img = Image.fromarray(sample_proxy(samples))
    ops = {2: Image.Transpose.FLIP_LEFT_RIGHT, 3: Image.Transpose.ROTATE_180,
           4: Image.Transpose.FLIP_TOP_BOTTOM, 5: Image.Transpose.TRANSPOSE,
           6: Image.Transpose.ROTATE_270, 7: Image.Transpose.TRANSVERSE,
           8: Image.Transpose.ROTATE_90}
    modules = ["stats", "colors", "structure", "indexed_color"]
    crop = (.125, .2, .875, .8)
    for frame in ("native", "display"):
        ref = img.transpose(ops[code]) if frame == "display" and code != 1 else img
        ctx = load_context(str(src), composite_alpha=True, coordinate_frame=frame)
        with ctx.pil:
            np.testing.assert_array_equal(np.asarray(ctx.visual_pil), np.asarray(ref))
        w, h = ref.size
        box = tuple(round(c * n) for c, n in zip(crop, (w, h, w, h)))
        cp = tmp_path / "expected.png"
        ref.crop(box).save(cp)
        result = _extract_from_source(str(src), modules=modules, crop=crop,
                                      coordinate_frame=frame)
        oracle = extract(str(cp), modules=modules)
        assert result.region["box_pixels"] == list(box)
        assert result.region["exif_applied"] == (frame == "display" and code != 1)
        assert result.region["coordinate_frame"] == (
            "crop-local-display" if frame == "display" else "crop-local-encoded")
        for m in modules:
            assert result.get(m).available == oracle.get(m).available
            assert result.get(m).data == oracle.get(m).data


def test_encoded_mapping_does_not_apply_gamma_or_sbit(tmp_path):
    p = tmp_path / "gray16.png"
    samples = np.array([[0, 128, 129, 32768, 65407, 65408, 65535]], dtype=np.uint16)
    write_png(p, samples, before=[(b"gAMA", struct.pack(">I", 45455)),
                                  (b"sBIT", b"\x0c")])
    ctx = load_context(str(p), composite_alpha=True)
    with ctx.pil:
        np.testing.assert_array_equal(np.asarray(ctx.visual_pil), sample_proxy(samples))
        assert ctx.pil.info["gamma"] == .45455
    with pytest.raises(ValueError):
        extract(str(p), color_mode="icc-srgb")


@pytest.mark.parametrize("key,late", [(32768, False), (32768, True), (1234, False)])
def test_gray16_keys_still_refused(tmp_path, key, late):
    p = tmp_path / "gray16.png"
    a = np.full((8, 8), 32769, dtype=np.uint16)
    tags = [(b"tRNS", struct.pack(">H", key))]
    write_png(p, a, after=tags if late else (), before=() if late else tags)
    with pytest.raises(ValueError):
        extract(str(p), modules=["stats"])
    with pytest.raises(ValueError):
        _extract_from_source(str(p), crop=(0, 0, 1, 1), modules=["stats"])


@pytest.mark.parametrize("ext,mode", [("png", "L"), ("tif", "I;16"), ("tif", "I;16B")])
def test_other_gray_formats_unchanged(tmp_path, ext, mode):
    p = tmp_path / f"image.{ext}"
    arr = np.arange(64).reshape((8, 8)) * 1000
    a = arr.astype("uint8" if mode == "L" else ">u2" if mode == "I;16B" else "<u2")
    Image.fromarray(a).save(p)
    with Image.open(p) as source:
        expected = np.asarray(source.convert("RGB"))
    ctx = load_context(str(p), composite_alpha=True)
    with ctx.pil:
        assert ctx.visual_pil is ctx.pil
        np.testing.assert_array_equal(ctx.rgb, expected)
