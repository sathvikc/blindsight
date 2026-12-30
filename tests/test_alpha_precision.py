"""File-backed PNG sample-key and associated-alpha regression fixtures."""
import binascii
import json
import struct
import subprocess
import sys
import zlib

import numpy as np
from PIL import Image, ImageFile, UnidentifiedImageError
import pytest

from blindsight import extract
from blindsight.context import load_context, decoded_png_gray_key
from blindsight.mcp_server import _extract_from_source


def _chunk(tag, data):
    return struct.pack("!I", len(data)) + tag + data + struct.pack("!I", binascii.crc32(tag + data) & 0xffffffff)


def _png(path, depth, color, rows, *, trns=None, palette=None, width=32):
    header = struct.pack("!2I5B", width, len(rows), depth, color, 0, 0, 0)
    data = b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", header)
    if palette is not None:
        data += _chunk(b"PLTE", palette)
    if trns is not None:
        data += _chunk(b"tRNS", trns)
    data += _chunk(b"IDAT", zlib.compress(b"".join(b"\0" + row for row in rows)))
    path.write_bytes(data + _chunk(b"IEND", b""))
    return path


def _packed(samples, depth):
    """Pack raw grayscale or palette samples into a PNG scanline."""
    if depth == 16:
        return struct.pack("!" + "H" * len(samples), *samples)
    if depth == 8:
        return bytes(samples)
    result = bytearray()
    for pos in range(0, len(samples), 8 // depth):
        value = 0
        for sample in samples[pos:pos + 8 // depth]:
            value = (value << depth) | sample
        result.append(value)
    return bytes(result)


def _crop(source, box):
    return _extract_from_source(str(source), modules=["stats", "colors"], crop=box)


def _check(source, expected, alpha, tmp_path):
    """All selected outputs equal an independent white RGB reference."""
    ctx = load_context(str(source), composite_alpha=True)
    np.testing.assert_array_equal(np.asarray(ctx.visual_pil.convert("RGB")), expected)
    reference = tmp_path / "reference.png"
    Image.fromarray(expected).save(reference)
    d = extract(str(source), modules=["stats", "colors"])
    assert d.to_json()["modules"] == extract(str(reference), modules=["stats", "colors"]).to_json()["modules"]
    counts = (int((alpha == 0).sum()), int(((alpha > 0) & (alpha < 255)).sum()), int((alpha == 255).sum()))
    if counts[0] or counts[1]:
        assert d.image_view == dict(alpha_composite="#ffffff", alpha_zero_pixels=counts[0], alpha_partial_pixels=counts[1], alpha_opaque_pixels=counts[2])
    else:
        assert d.image_view is None
    full = _crop(source, (0, 0, 1, 1))
    assert full.image_view == d.image_view
    assert full.to_json()["modules"] == d.to_json()["modules"]
    # A crop of the opaque half of every fixture should equal its independent reference.
    crop = _crop(source, (.5, 0, 1, 1))
    ref_crop = tmp_path / "crop-reference.png"
    Image.fromarray(expected[:, expected.shape[1] // 2:]).save(ref_crop)
    assert crop.to_json()["modules"] == extract(str(ref_crop), modules=["stats", "colors"]).to_json()["modules"]
    assert crop.image_view is None
    left = _crop(source, (0, 0, .5, 1))
    left_ref = tmp_path / "left-reference.png"
    Image.fromarray(expected[:, :expected.shape[1] // 2]).save(left_ref)
    assert left.to_json()["modules"] == extract(str(left_ref), modules=["stats", "colors"]).to_json()["modules"]
    left_alpha = alpha[:, :alpha.shape[1] // 2]
    if (left_alpha < 255).any():
        assert left.image_view["alpha_zero_pixels"] == int((left_alpha == 0).sum())
        assert left.image_view["alpha_partial_pixels"] == int(((left_alpha > 0) & (left_alpha < 255)).sum())
    else:
        assert left.image_view is None


@pytest.mark.parametrize("depth,key", [(1, 0), (1, 1), (2, 2), (4, 2), (8, 2),
                                         (1, 2), (1, 256), (1, 65535), (2, 7), (2, 256),
                                         (4, 16), (4, 255), (4, 65535)])
@pytest.mark.parametrize("used", [True, False])
def test_gray_key_precision(depth, key, used, tmp_path):
    maximum = (1 << depth) - 1
    encoded_key, key = key, key & maximum
    opaque = maximum if key != maximum else 0
    samples = ([key] * 16 if used else [opaque] * 16) + [opaque] * 16
    path = _png(tmp_path / "gray.png", depth, 0, [_packed(samples, depth)] * 16, trns=struct.pack("!H", encoded_key))
    raw = np.tile(np.array(samples, dtype="uint8"), (16, 1))
    alpha = np.where(raw == key, 0, 255).astype("uint8")
    expanded = raw * (255 // maximum)
    gray = np.where(alpha == 0, 255, expanded).astype("uint8")
    expected = np.repeat(gray[:, :, None], 3, axis=2)
    _check(path, expected, alpha, tmp_path)
    assert load_context(str(path)).image_view is None  # historical pairwise loader


@pytest.mark.parametrize("depth", [1, 2, 4, 8])
@pytest.mark.parametrize("used", [True, False])
def test_palette_keys(depth, used, tmp_path):
    samples = ([0] * 16 if used else [1] * 16) + [1] * 16
    palette = bytes([10, 20, 30, 50, 100, 150])
    path = _png(tmp_path / "palette.png", depth, 3, [_packed(samples, depth)] * 16,
                trns=bytes([0, 255]), palette=palette)
    raw = np.tile(np.array(samples, dtype="uint8"), (16, 1))
    alpha = np.where(raw == 0, 0, 255).astype("uint8")
    expected = np.asarray([[255, 255, 255], [50, 100, 150]], dtype="uint8")[raw]
    _check(path, expected, alpha, tmp_path)


@pytest.mark.parametrize("color", [0, 2])
@pytest.mark.parametrize("key", [0, 255, 256, 1000, 65535])
def test_16bit_png_key_rejects_before_visual_extraction_and_crop(color, key, tmp_path):
    if color == 2:
        values = [(key, 2000, 3000), (key, 2000, 3001), (65535, 0, 0), (key, 2000, 3000)] * 8
        rows = [struct.pack("!96H", *(v for triple in values for v in triple))] * 16
        trns = struct.pack("!3H", key, 2000, 3000)
    else:
        rows = [_packed([0, key, 65535, key] * 8, 16)] * 16
        trns = struct.pack("!H", key)
    path = _png(tmp_path / "key16.png", 16, color, rows, trns=trns)
    with pytest.raises(ValueError, match="16-bit PNG transparency keys are unsupported"):
        extract(str(path), modules=["stats"])
    for box in [(0, 0, 1, 1), (.25, .25, .75, .75)]:
        with pytest.raises(ValueError, match="16-bit PNG transparency keys are unsupported"):
            _crop(path, box)
    assert load_context(str(path)).image_view is None


@pytest.mark.parametrize("color", [0, 2])
def test_opaque_16bit_png_preserves_alpha_scope_and_measures_gray_range(color, tmp_path):
    row = _packed([0, 1000, 65535, 3001] * 8, 16) if color == 0 else struct.pack("!96H", *([1000, 2000, 3000] * 32))
    path = _png(tmp_path / "opaque16.png", 16, color, [row] * 16)
    old = load_context(str(path))
    new = load_context(str(path), composite_alpha=True)
    assert new.image_view is None
    if color == 0:
        # 0.31.1 corrects only still opaque gray16 extraction. Pairwise
        # retains the historical clipping; opaque RGB16 is unchanged.
        expected = np.tile(np.array([0, 4, 255, 12], dtype=np.uint8), (16, 8))
        np.testing.assert_array_equal(new.rgb, np.repeat(expected[..., None], 3, axis=-1))
        clipped = np.tile(np.array([0, 255, 255, 255], dtype=np.uint8), (16, 8))
        np.testing.assert_array_equal(old.rgb, np.repeat(clipped[..., None], 3, axis=-1))
    else:
        np.testing.assert_array_equal(old.rgb, new.rgb)
    assert _crop(path, (0, 0, 1, 1)).image_view is None


def _associated_tiff(path, alpha_associated, alpha, gray):
    """Valid 8x8 little-endian one-strip grayscale TIFF, with exact alpha tag."""
    tags = [(256, 3, 1, 8), (257, 3, 1, 8), (258, 3, 2, 8 | (8 << 16)),
            (259, 3, 1, 1), (262, 3, 1, 1), (273, 4, 1, 0), (277, 3, 1, 2),
            (278, 4, 1, 8), (279, 4, 1, 128), (284, 3, 1, 1),
            (338, 3, 1, 1 if alpha_associated else 2)]
    strip = 8 + 2 + len(tags) * 12 + 4
    tags[5] = (273, 4, 1, strip)
    path.write_bytes(b"II" + struct.pack("<HIH", 42, 8, len(tags)) +
                     b"".join(struct.pack("<HHII", *tag) for tag in tags) + struct.pack("<I", 0) +
                     bytes([gray, alpha]) * 64)
    return path


@pytest.mark.parametrize("associated", [True, False])
@pytest.mark.parametrize("alpha", [0, 128, 255])
def test_file_backed_associated_grayscale_alpha(associated, alpha, tmp_path):
    stored = min(alpha, 30) if associated else 60
    path = _associated_tiff(tmp_path / "alpha.tiff", associated, alpha, stored)
    try:
        with Image.open(path) as source:
            assert source.mode == ("La" if associated else "LA")
    except UnidentifiedImageError:
        # Older supported Pillow builds (verified 10.4.0) lack this TIFF
        # decoder mode. They must raise instead of returning opaque pixels.
        if not associated:
            raise
        with pytest.raises(UnidentifiedImageError):
            extract(str(path), modules=["stats"])
        with pytest.raises(UnidentifiedImageError):
            _crop(path, (0, 0, 1, 1))
        return
    # Associated alpha must be unpremultiplied using decoded floor division,
    # then composited with Pillow's 8-bit rounded source-over convention.
    gray = (stored * 255 // alpha) if associated and alpha else stored
    expected = (gray * alpha + 255 * (255 - alpha) + 127) // 255
    ctx = load_context(str(path), composite_alpha=True)
    assert ctx.visual_pil.convert("RGB").getpixel((0, 0)) == (expected,) * 3
    crop = _crop(path, (0, 0, 1, 1))
    full = extract(str(path), modules=["stats", "colors"])
    assert crop.image_view == full.image_view
    assert crop.to_json()["modules"] == full.to_json()["modules"]
    if alpha == 255:
        assert full.image_view is None
    else:
        assert full.image_view["alpha_zero_pixels"] == (64 if alpha == 0 else 0)
        assert full.image_view["alpha_partial_pixels"] == (64 if alpha == 128 else 0)


def test_malformed_or_truncated_keyed_png_never_yields_descriptor(tmp_path):
    path = _png(tmp_path / "bad.png", 2, 0, [_packed([0, 1, 2, 3] * 8, 2)] * 16, trns=struct.pack("!H", 7))
    raw = path.read_bytes()
    path.write_bytes(raw[:33] + _chunk(b"tRNS", struct.pack("!H", 1)) + raw[33:])
    for call in (lambda: extract(str(path), modules=["stats"]),
                 lambda: _crop(path, (0, 0, 1, 1))):
        with pytest.raises(ValueError, match="invalid, late or duplicate grayscale PNG transparency chunk"):
            call()
    valid = _png(tmp_path / "short.png", 16, 2, [struct.pack("!96H", *([1000, 2000, 3000] * 32))] * 16, trns=struct.pack("!3H", 1000, 2000, 3000))
    valid.write_bytes(valid.read_bytes()[:45])
    with pytest.raises((OSError, SyntaxError, ValueError)):
        extract(str(valid), modules=["stats"])
    with pytest.raises((OSError, SyntaxError, ValueError)):
        _crop(valid, (0, 0, 1, 1))


def test_16bit_key_cli_and_mcp_errors_are_explicit(tmp_path):
    p = _png(tmp_path / "key16.png", 16, 2, [struct.pack("!96H", *([1000, 2000, 3000] * 32))] * 16, trns=struct.pack("!3H", 1000, 2000, 3000))
    c = subprocess.run([sys.executable, "-m", "blindsight", str(p), "-m", "stats", "-f", "json"], text=True, capture_output=True)
    assert c.returncode != 0 and not c.stdout
    assert "16-bit PNG transparency keys are unsupported" in c.stderr
    for tool, extra in [("describe_image", {}), ("inspect_region", dict(x0=0, y0=0, x1=1, y1=1))]:
        request = dict(jsonrpc="2.0", id=1, method="tools/call", params=dict(name=tool, arguments=dict(source=str(p), modules=["stats"], format="json", **extra)))
        c = subprocess.run([sys.executable, "-m", "blindsight.mcp_server"], input=json.dumps(request) + "\n", text=True, capture_output=True, check=True)
        result = json.loads(c.stdout)["result"]
        assert result["isError"] is True
        assert "16-bit PNG transparency keys are unsupported" in result["content"][0]["text"]


def test_truecolor_8bit_key_and_nearby_opaque_sample(tmp_path):
    key = (10, 20, 30)
    next_color = (10, 20, 31)
    values = [key] * 16 + [next_color] * 16
    row = bytes(v for pixel in values for v in pixel)
    p = _png(tmp_path / "rgb8.png", 8, 2, [row] * 16, trns=struct.pack("!3H", *key))
    expected = np.tile(np.array([[255, 255, 255]] * 16 + [next_color] * 16, dtype=np.uint8), (16, 1, 1))
    alpha = np.tile(np.array([0] * 16 + [255] * 16, dtype=np.uint8), (16, 1))
    _check(p, expected, alpha, tmp_path)


@pytest.mark.parametrize("depth", [2, 4, 8])
def test_partial_palette_alpha_is_exact(depth, tmp_path):
    samples = [0, 1] * 8 + [2] * 16
    colors = np.array([[10, 20, 30], [50, 100, 150], [250, 200, 150]], dtype=np.uint32)
    p = _png(tmp_path / "partial.png", depth, 3, [_packed(samples, depth)] * 16,
             trns=bytes([0, 128, 255]), palette=bytes(colors.astype("uint8").flatten()))
    raw = np.tile(np.array(samples, dtype="uint8"), (16, 1))
    alpha = np.asarray([0, 128, 255], dtype="uint8")[raw]
    a = alpha.astype(np.uint32)[:, :, None]
    expected = ((colors[raw] * a + 255 * (255 - a) + 127) // 255).astype("uint8")
    _check(p, expected, alpha, tmp_path)


def test_16bit_unused_key_is_also_rejected(tmp_path):
    p = _png(tmp_path / "unused.png", 16, 2, [struct.pack("!96H", *([2000, 4000, 6000] * 32))] * 16,
             trns=struct.pack("!3H", 1000, 2000, 3000))
    with pytest.raises(ValueError, match="16-bit PNG transparency keys are unsupported"):
        extract(str(p), modules=["stats"])
    with pytest.raises(ValueError, match="16-bit PNG transparency keys are unsupported"):
        _crop(p, (.5, 0, 1, 1))


@pytest.mark.parametrize("key", [2, 6])
def test_gray2_key_apng_first_frame_not_second(tmp_path, key):
    p = tmp_path / "animated.png"
    header = _chunk(b"IHDR", struct.pack("!2I5B", 32, 16, 2, 0, 0, 0, 0))
    frame = lambda sequence: _chunk(b"fcTL", struct.pack("!5I2H2B", sequence, 32, 16, 0, 0, 1, 10, 0, 0))
    first = [2] * 16 + [1] * 16
    second = [3] * 32
    compress = lambda samples: zlib.compress((b"\0" + _packed(samples, 2)) * 16)
    p.write_bytes(b"\x89PNG\r\n\x1a\n" + header + _chunk(b"tRNS", struct.pack("!H", key)) +
                  _chunk(b"acTL", struct.pack("!2I", 2, 0)) + frame(0) +
                  _chunk(b"IDAT", compress(first)) + frame(1) +
                  _chunk(b"fdAT", struct.pack("!I", 2) + compress(second)) + _chunk(b"IEND", b""))
    expected = np.repeat(np.tile(np.array([255] * 16 + [85] * 16, dtype=np.uint8), (16, 1))[:, :, None], 3, axis=2)
    alpha = np.tile(np.array([0] * 16 + [255] * 16, dtype=np.uint8), (16, 1))
    _check(p, expected, alpha, tmp_path)
    with pytest.raises(ValueError):
        extract(str(p), modules=["stats"], frame_index=1)


@pytest.mark.parametrize("depth,color", [(2, 0), (8, 2), (16, 2)])
def test_malformed_late_png_key_does_not_become_visible(depth, color, tmp_path):
    path = tmp_path / "late-key.png"
    row = _packed([2] * 32, depth) if color == 0 else (struct.pack("!96H", *([1000, 2000, 3000] * 32)) if depth == 16 else bytes([1, 2, 3] * 32))
    trns = struct.pack("!H", 2) if color == 0 else (struct.pack("!3H", 1000, 2000, 3000) if depth == 16 else struct.pack("!3H", 1, 2, 3))
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", struct.pack("!2I5B", 32, 16, depth, color, 0, 0, 0)) +
                     _chunk(b"IDAT", zlib.compress((b"\0" + row) * 16)) +
                     _chunk(b"tRNS", trns) + _chunk(b"IEND", b""))
    with pytest.raises((ValueError, OSError)):
        extract(str(path), modules=["stats"])
    with pytest.raises((ValueError, OSError)):
        _crop(path, (0, 0, 1, 1))


def test_installed_entrypoints_and_inline_crop_gray2(tmp_path):
    import base64
    p = _png(tmp_path / "gray2.png", 2, 0, [_packed([2] * 16 + [1] * 16, 2)] * 16,
             trns=struct.pack("!H", 2))
    api = extract(str(p), modules=["stats", "colors"]).to_json()
    cli = subprocess.run([sys.executable, "-m", "blindsight", str(p), "-m", "stats,colors", "-f", "json"],
                         text=True, capture_output=True, check=True)
    assert json.loads(cli.stdout) == api
    def call(name, source, **extra):
        request = dict(jsonrpc="2.0", id=1, method="tools/call", params=dict(name=name, arguments=dict(source=source, modules=["stats", "colors"], format="json", **extra)))
        c = subprocess.run([sys.executable, "-m", "blindsight.mcp_server"], input=json.dumps(request) + "\n", text=True, capture_output=True, check=True)
        result = json.loads(c.stdout)["result"]
        assert not result["isError"]
        return json.loads(result["content"][0]["text"])
    assert call("describe_image", str(p)) == api
    inline = "data:image/png;base64," + base64.b64encode(p.read_bytes()).decode("ascii")
    crop = call("inspect_region", inline, x0=0, y0=0, x1=.5, y1=1)
    assert crop["image_view"] == dict(alpha_composite="#ffffff", alpha_zero_pixels=256, alpha_partial_pixels=0, alpha_opaque_pixels=0)
    assert crop["region"]["box_pixels"] == [0, 0, 16, 16]
    ref = tmp_path / "white.png"
    Image.new("RGB", (16, 16), "white").save(ref)
    assert crop["modules"] == extract(str(ref), modules=["stats", "colors"]).to_json()["modules"]


@pytest.mark.parametrize("depth,key", [(depth, key) for depth in (1, 2, 4, 8) for key in range(1 << depth)])
def test_exhaustive_gray_png_key_mask_and_crop(depth, key, tmp_path):
    """All 278 valid source sample keys, including white mode-1 on Pillow 10."""
    maximum = (1 << depth) - 1
    half = max(8, maximum + 1)
    opaque = 0 if key != 0 else maximum
    mixed = list(range(maximum + 1)) * (half // (maximum + 1))
    samples = [opaque] * half + mixed
    path = _png(tmp_path / "all-keys.png", depth, 0, [_packed(samples, depth)] * 8,
                trns=struct.pack("!H", key), width=2*half)
    raw = np.tile(np.array(samples, dtype=np.uint8), (8, 1))
    mask = raw == key
    gray = np.where(mask, 255, raw * (255 // maximum)).astype(np.uint8)
    expected = np.repeat(gray[:, :, None], 3, axis=2)
    ctx = load_context(str(path), composite_alpha=True)
    np.testing.assert_array_equal(np.asarray(ctx.visual_pil.convert("RGB")), expected)
    d = extract(str(path), modules=["stats"])
    assert d.image_view == dict(alpha_composite="#ffffff", alpha_zero_pixels=int(mask.sum()),
                                alpha_partial_pixels=0, alpha_opaque_pixels=int((~mask).sum()))
    assert _extract_from_source(str(path), modules=["stats"], crop=(0, 0, .5, 1)).image_view is None
    right = _extract_from_source(str(path), modules=["stats"], crop=(.5, 0, 1, 1))
    assert right.image_view == dict(alpha_composite="#ffffff", alpha_zero_pixels=int(mask[:, half:].sum()),
                                    alpha_partial_pixels=0, alpha_opaque_pixels=int((~mask[:, half:]).sum()))


def _with_orientation(path, code):
    # eXIf is the raw TIFF data following the six-byte EXIF wrapper.
    exif = Image.Exif()
    exif[274] = code
    data = path.read_bytes()
    path.write_bytes(data[:33] + _chunk(b"eXIf", exif.tobytes()[6:]) + data[33:])
    return path


@pytest.mark.parametrize("depth,key", [(depth, key) for depth in (1, 2, 4, 8) for key in range(1 << depth)])
def test_display_preserves_all_gray_keys(depth, key, tmp_path):
    maximum = (1 << depth) - 1
    half = max(8, maximum + 1)
    opaque = 0 if key else maximum
    samples = [opaque] * half + list(range(maximum + 1)) * (half // (maximum + 1))
    p = _png(tmp_path / "key-display.png", depth, 0, [_packed(samples, depth)] * 8,
             trns=struct.pack("!H", key), width=half*2)
    _with_orientation(p, 6)
    raw = np.tile(np.array(samples, dtype=np.uint8), (8, 1))
    mask = raw == key
    gray = np.where(mask, 255, raw * (255 // maximum)).astype(np.uint8)
    expected = np.repeat(np.rot90(gray, -1)[:, :, None], 3, axis=2)
    ctx = load_context(str(p), composite_alpha=True, coordinate_frame="display")
    np.testing.assert_array_equal(np.asarray(ctx.visual_pil), expected)
    assert ctx.image_view["alpha_zero_pixels"] == int(mask.sum())
    # Display top half corresponds to the all-opaque encoded left half.
    top = _extract_from_source(str(p), modules=["stats", "colors"], crop=(0, 0, 1, .5), coordinate_frame="display")
    assert top.image_view is None
    bottom = _extract_from_source(str(p), modules=["stats", "colors"], crop=(0, .5, 1, 1), coordinate_frame="display")
    assert bottom.image_view["alpha_zero_pixels"] == int(mask.sum())
    reference=tmp_path/"ref-display.png"
    Image.fromarray(expected[half:]).save(reference)
    assert bottom.to_json()["modules"] == extract(str(reference), modules=["stats", "colors"]).to_json()["modules"]


@pytest.mark.parametrize("depth",[1,2,4,8])
def test_display_preserves_palette_key(depth,tmp_path):
    samples=[0]*16+[1]*16
    p=_png(tmp_path/"palette-display.png",depth,3,[_packed(samples,depth)]*12,
           palette=bytes([10,20,30,50,100,150]),trns=bytes([0,128]))
    _with_orientation(p,7)
    raw=np.tile(np.array(samples,dtype=np.uint8),(12,1))
    expected=np.array([[255,255,255],[152,177,202]],dtype=np.uint8)[raw].transpose(1,0,2)[::-1,::-1]
    ctx=load_context(str(p),composite_alpha=True,coordinate_frame="display")
    np.testing.assert_array_equal(np.asarray(ctx.visual_pil),expected)
    assert ctx.image_view["alpha_partial_pixels"]==192
    crop=_extract_from_source(str(p),modules=["stats","colors"],crop=(0,0,1,.5),coordinate_frame="display")
    assert crop.image_view["alpha_partial_pixels"]==192


def test_display_refuses_high_precision_key_before_transform(tmp_path):
    p=_png(tmp_path/"high-key.png",16,0,[_packed([0,1000,65535,1000]*8,16)]*16,
           trns=struct.pack("!H",1000))
    _with_orientation(p,6)
    with pytest.raises(ValueError,match="16-bit PNG transparency keys are unsupported"):
        extract(str(p),modules=["stats"],coordinate_frame="display")
    with pytest.raises(ValueError,match="16-bit PNG transparency keys are unsupported"):
        _extract_from_source(str(p),modules=["stats"],crop=(0,0,1,1),coordinate_frame="display")


@pytest.mark.parametrize("kind", ["long-key", "bad-crc", "cap"])
def test_raw_gray_key_rejects_incomplete_metadata(tmp_path, monkeypatch, kind):
    p = _png(tmp_path / "key.png", 2, 0, [_packed([2] * 32, 2)] * 16,
             trns=struct.pack("!H", 2))
    raw = p.read_bytes()
    if kind == "long-key":
        p.write_bytes(raw[:33] + _chunk(b"tRNS", b"\0\2\0") + raw[47:])
        match = "invalid, late or duplicate"
    elif kind == "bad-crc":
        p.write_bytes(raw[:46] + bytes([raw[46] ^ 1]) + raw[47:])
        # Some applications relax Pillow's checksum handling. Our sample
        # comparison still requires a verified key.
        monkeypatch.setattr(ImageFile, "LOAD_TRUNCATED_IMAGES", True)
        match = "checksum"
    else:
        monkeypatch.setattr("blindsight.context._MAX_PNG_METADATA_CHUNKS", 1)
        match = "chunk cap"
    for call in (lambda: extract(str(p), modules=["stats"]),
                 lambda: _crop(p, (0, 0, 1, 1))):
        with pytest.raises(ValueError, match=match):
            call()


@pytest.mark.parametrize("kind", ["missing-key", "truncated-header", "truncated-key", "truncated-crc", "missing-idat"])
def test_open_png_source_changed_before_key_validation(tmp_path, kind):
    from io import BytesIO

    p = _png(tmp_path / "key.png", 2, 0, [_packed([2] * 32, 2)] * 16,
             trns=struct.pack("!H", 2))
    raw = p.read_bytes()
    # The open decoder retains metadata, but its underlying seekable
    # source may no longer contain the bytes it originally inspected.
    with BytesIO(raw) as source, Image.open(source) as image:
        position = source.tell()
        source.seek(0)
        altered = {"missing-key": raw[:33] + raw[47:],
                   "truncated-header": raw[:37],
                   "truncated-key": raw[:42],
                   "truncated-crc": raw[:45],
                   "missing-idat": raw[:47] + raw[-12:]}[kind]
        source.write(altered)
        source.truncate()
        source.seek(position)
        with pytest.raises(ValueError, match="unavailable|truncated|checksum"):
            decoded_png_gray_key(image)
        assert source.tell() == position


@pytest.mark.parametrize("late_key", [1, 6])
def test_late_duplicate_grayscale_key_refused(tmp_path, late_key):
    p = _png(tmp_path / "duplicate.png", 2, 0,
             [_packed([2] * 16 + [1] * 16, 2)] * 16, trns=struct.pack("!H", 6))
    raw = p.read_bytes()
    p.write_bytes(raw[:-12] + _chunk(b"tRNS", struct.pack("!H", late_key)) + raw[-12:])
    for call in (lambda: extract(str(p), modules=["stats"]),
                 lambda: _crop(p, (0, 0, 1, 1))):
        with pytest.raises(ValueError, match="late or duplicate"):
            call()


# Existing ordinary visual PNG support: validate key structure before allowing
# a decoder to interpret it. Indexed alpha tables remain independent of depth.
_KEYED_FORMATS = [(8, 0), (8, 2), (1, 3), (2, 3), (4, 3), (8, 3)]


def _ordinary_keyed_png(path, depth, color):
    if color == 0:
        row, key, other, palette = bytes([0, 1] * 16), b"\0\0", b"\0\1", None
    elif color == 2:
        row = bytes([0, 1, 2, 1, 2, 3] * 16)
        key, other = struct.pack("!3H", 0, 1, 2), struct.pack("!3H", 1, 2, 3)
        palette = bytes([0, 1, 2, 1, 2, 3])  # optional truecolor suggested palette
    else:
        row = _packed([0, 1] * 16, depth)
        key, other, palette = bytes([0, 255]), bytes([255, 0]), bytes([0, 0, 0, 20, 30, 40])
    _png(path, depth, color, [row] * 16, trns=key, palette=palette)
    key_chunk = _chunk(b"tRNS", key)
    return path.read_bytes(), key_chunk, _chunk(b"tRNS", other), palette


@pytest.mark.parametrize("depth,color", _KEYED_FORMATS)
@pytest.mark.parametrize("variant", ["early", "late-other", "late-same", "oversized", "bad-crc"])
def test_supported_png_key_requires_unique_valid_chunk(depth, color, variant, tmp_path, monkeypatch):
    path = tmp_path / "key.png"
    raw, key, other, _ = _ordinary_keyed_png(path, depth, color)
    start = raw.index(key)
    if variant == "early":
        altered = raw[:start] + other + raw[start:]
    elif variant in ("late-other", "late-same"):
        altered = raw[:-12] + (other if variant == "late-other" else key) + raw[-12:]
    elif variant == "oversized":
        altered = raw[:start] + _chunk(b"tRNS", key[8:-4] + b"\0") + raw[start+len(key):]
    else:
        altered = raw[:start+len(key)-1] + bytes([key[-1] ^ 1]) + raw[start+len(key):]
        monkeypatch.setattr(ImageFile, "LOAD_TRUNCATED_IMAGES", True)
    path.write_bytes(altered)
    for call in (lambda: extract(path, modules=["stats"]),
                 lambda: _crop(path, (0, 0, 1, 1))):
        with pytest.raises(ValueError, match="transparency (chunk|checksum)"):
            call()


@pytest.mark.parametrize("depth,color", [(8, 2), (1, 3), (2, 3), (4, 3), (8, 3)])
def test_png_key_must_follow_palette(depth, color, tmp_path):
    path = tmp_path / "key.png"
    raw, key, _, palette = _ordinary_keyed_png(path, depth, color)
    plte = _chunk(b"PLTE", palette)
    assert raw[33:].startswith(plte + key)
    path.write_bytes(raw[:33] + key + plte + raw[33+len(plte)+len(key):])
    for call in (lambda: extract(path, modules=["stats"]),
                 lambda: _crop(path, (0, 0, 1, 1))):
        with pytest.raises(ValueError, match="palette follows transparency|transparency chunk"):
            call()


@pytest.mark.parametrize("variant", ["duplicate", "too-many"])
def test_png_palette_bounds_for_transparency(variant, tmp_path):
    path = tmp_path / "key.png"
    raw, key, _, palette = _ordinary_keyed_png(path, 1, 3)
    plte = _chunk(b"PLTE", palette)
    altered = plte + plte if variant == "duplicate" else _chunk(b"PLTE", palette + bytes([90, 80, 70]))
    path.write_bytes(raw[:33] + altered + raw[33+len(plte):])
    with pytest.raises(ValueError, match="invalid PNG palette for transparency"):
        extract(path, modules=["stats"])


@pytest.mark.parametrize("depth", [1, 2, 4, 8])
@pytest.mark.parametrize("table", [b"", bytes([128]), bytes([0, 255])])
def test_indexed_key_table_can_be_short_or_empty(depth, table, tmp_path):
    path = _png(tmp_path / "table.png", depth, 3, [_packed([0] * 16 + [1] * 16, depth)] * 16,
                palette=bytes([0, 10, 20, 30, 40, 50]), trns=table)
    a = np.array([table[0] if table else 255, 255], dtype=np.uint32)
    source = np.array([[0, 10, 20], [30, 40, 50]], dtype=np.uint32)
    colors = ((source * a[:, None] + 255 * (255 - a[:, None]) + 127) // 255).astype("uint8")
    samples = np.tile(np.array([0] * 16 + [1] * 16), (16, 1))
    _check(path, colors[samples], a[samples].astype("uint8"), tmp_path)


@pytest.mark.parametrize("color,key", [(0, (256,)), (2, (256, 257, 258))])
def test_8bit_key_unused_high_bits_unchanged(color, key, tmp_path):
    ordinary = [0, 1] if color == 0 else [(0, 1, 2), (1, 2, 3)]
    first, second = ([ordinary[0]], [ordinary[1]]) if color == 0 else ordinary
    row = bytes(list(first) * 16 + list(second) * 16)
    path = _png(tmp_path / "high.png", 8, color, [row] * 16, trns=struct.pack("!"+"H"*len(key), *key))
    opaque = (1, 1, 1) if color == 0 else second
    expected = np.tile(np.array([(255,255,255)] * 16 + [opaque] * 16, dtype="uint8"), (16, 1, 1))
    alpha = np.tile(np.array([0] * 16 + [255] * 16, dtype="uint8"), (16, 1))
    _check(path, expected, alpha, tmp_path)


@pytest.mark.parametrize("depth,color", [(8, 2), (1, 3), (8, 3)])
def test_key_scan_restores_decoder_cursor_and_bounds(depth, color, tmp_path, monkeypatch):
    path = tmp_path / "key.png"
    _ordinary_keyed_png(path, depth, color)
    with Image.open(path) as image:
        pos = image.fp.tell()
        assert decoded_png_gray_key(image) is None
        assert image.fp.tell() == pos
        monkeypatch.setattr("blindsight.context._MAX_PNG_METADATA_CHUNKS", 1)
        with pytest.raises(ValueError, match="chunk cap"):
            decoded_png_gray_key(image)
        assert image.fp.tell() == pos


def test_rgb_key_after_optional_palette_unchanged(tmp_path):
    path = tmp_path / "rgb.png"
    first, second = (0, 1, 2), (1, 2, 3)
    row = bytes(list(first)*16 + list(second)*16)
    _png(path, 8, 2, [row]*16, palette=bytes(first+second), trns=struct.pack("!3H", *first))
    expected = np.tile(np.array([(255,255,255)]*16 + [second]*16, dtype="uint8"), (16,1,1))
    alpha = np.tile(np.array([0]*16 + [255]*16, dtype="uint8"), (16,1))
    _check(path, expected, alpha, tmp_path)


@pytest.mark.parametrize("depth,key", [(1, 1), (2, 1), (4, 1), (2, 0x101), (4, 0x101),
                                        (1, 0), (2, 0), (4, 0), (8, 85)])
def test_appearance_pairwise_respects_used_gray_keys(depth, key, tmp_path):
    from blindsight import find_occurrences, measure_viewport_overlap
    sample = 85 if depth == 8 else 1
    rows = [_packed([0, sample] * 100, depth)] * 200
    opaque = _png(tmp_path / "opaque.png", depth, 0, rows, width=200)
    keyed = _png(tmp_path / "keyed.png", depth, 0, rows, width=200, trns=struct.pack("!H", key))
    assert extract(str(keyed), modules=["stats"]).image_view["alpha_zero_pixels"] == 20_000
    for first, second in [(keyed, opaque), (opaque, keyed)]:
        for result in (find_occurrences(first, second), measure_viewport_overlap(first, second),
                       find_occurrences(first, second, match_mode="exact")):
            assert result["status"] == "abstain" and result["reason"] == "nonopaque_image"
            assert not result.get("matches") and "count" not in result and "offset" not in result


@pytest.mark.parametrize("depth,key", [(1, 1), (2, 3), (4, 15), (8, 255)])
def test_pairwise_unused_gray_key_keeps_opaque_result(depth, key, tmp_path):
    from blindsight import find_occurrences, measure_viewport_overlap
    sample = 0 if depth == 1 else 85 if depth == 8 else 1
    rows = [_packed([0, sample] * 100, depth)] * 200
    opaque = _png(tmp_path / "opaque.png", depth, 0, rows, width=200)
    keyed = _png(tmp_path / "unused.png", depth, 0, rows, width=200, trns=struct.pack("!H", key))
    assert extract(str(keyed), modules=["stats"]).image_view is None
    baseline = find_occurrences(opaque, opaque)
    assert baseline["status"] == ("abstain" if depth == 1 else "matches")
    for first, second in [(keyed, opaque), (opaque, keyed)]:
        assert find_occurrences(first, second) == baseline
        overlap = measure_viewport_overlap(first, second)
        assert overlap["status"] == "identical_raster" and "offset" not in overlap
        exact = find_occurrences(first, second, match_mode="exact")
        assert exact["status"] == "complete" and exact["count"] == 1


@pytest.mark.parametrize("depth", [2, 4])
def test_one_gray_key_outside_occurrence_and_pixel_crop_still_refuses(depth, tmp_path):
    from blindsight import find_occurrences, measure_viewport_overlap, compare_pixel_changes
    raw = np.random.default_rng(456 + depth).choice([0, 2, 3], size=(200, 200))
    raw[-1, -1] = 1
    rows = [_packed(r.tolist(), depth) for r in raw]
    opaque = _png(tmp_path / "opaque.png", depth, 0, rows, width=200)
    keyed = _png(tmp_path / "outside.png", depth, 0, rows, width=200, trns=b"\0\1")
    query = _png(tmp_path / "query.png", depth, 0, [_packed(r.tolist(), depth) for r in raw[12:28,20:36]], width=16)
    assert extract(str(keyed), modules=["stats"]).image_view["alpha_zero_pixels"] == 1
    assert find_occurrences(query, opaque)["matches"][0]["box_pixels"] == [20, 12, 36, 28]
    assert find_occurrences(query, keyed)["reason"] == "nonopaque_image"
    assert find_occurrences(query, keyed, match_mode="exact")["reason"] == "nonopaque_image"
    assert measure_viewport_overlap(keyed, opaque)["reason"] == "nonopaque_image"
    assert compare_pixel_changes(keyed, opaque, crop=(0, 0, .1, .1))["reason"] == "nonopaque_image"


@pytest.mark.parametrize("depth", [1, 2, 4])
@pytest.mark.parametrize("malformed", ["late", "duplicate"])
def test_pairwise_lowbit_gray_malformed_key_raises(depth, malformed, tmp_path):
    from blindsight import find_occurrences, measure_viewport_overlap
    rows = [_packed([0, 1] * 100, depth)] * 200
    opaque = _png(tmp_path / "opaque.png", depth, 0, rows, width=200)
    invalid = _png(tmp_path / "invalid.png", depth, 0, rows, width=200,
                   trns=b"\0\1" if malformed == "duplicate" else None)
    data = invalid.read_bytes()
    pos = -12 if malformed == "late" else 33
    invalid.write_bytes(data[:pos] + _chunk(b"tRNS", b"\0\1") + data[pos:])
    for first, second in [(invalid, opaque), (opaque, invalid)]:
        with pytest.raises((ValueError, OSError)):
            find_occurrences(first, second)
        with pytest.raises((ValueError, OSError)):
            measure_viewport_overlap(first, second)


def test_lowbit_opacity_does_not_precede_dimensions_and_animation(monkeypatch, tmp_path):
    from blindsight import find_occurrences, measure_viewport_overlap
    from blindsight import image_occurrences as mod
    def unexpected(*args, **kwargs):
        raise AssertionError("opacity must follow header/animation admission")
    monkeypatch.setattr(mod, "load_visual_source", unexpected)
    opaque = _png(tmp_path / "opaque.png", 2, 0, [_packed([0, 1] * 100, 2)] * 200, width=200)
    too_wide = _png(tmp_path / "wide.png", 2, 0, [_packed([0] * 4100, 2)] * 200, width=4100)
    anim = tmp_path / "motion.png"
    Image.new("L", (200,200), 0).save(anim, save_all=True,
                                      append_images=[Image.new("L", (200,200), 255)], duration=100)
    assert find_occurrences(opaque, too_wide)["reason"] == "input_cap"
    assert measure_viewport_overlap(opaque, too_wide)["reason"] == "different_dimensions"
    assert measure_viewport_overlap(too_wide, too_wide)["reason"] == "input_cap"
    assert find_occurrences(opaque, anim)["reason"] == "animated_image"
    assert measure_viewport_overlap(opaque, anim)["reason"] == "animated_image"
