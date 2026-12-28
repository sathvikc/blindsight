"""Explicit PNG display coordinates must use unambiguous source metadata."""
from io import BytesIO
import json
import struct
import subprocess
import sys
import zlib

import numpy as np
from PIL import Image, ImageFile
import pytest

from blindsight import compare_images, extract
from blindsight.context import load_context, _png_display_exif_chunk
from blindsight.mcp_server import _extract_from_source


def _chunk(tag, data):
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))


def _exif(code):
    e = Image.Exif()
    e[274] = code
    return e.tobytes()


def _png_parts():
    pixels = np.zeros((16, 32, 3), dtype=np.uint8)
    pixels[:8, :16] = (255, 0, 0)
    pixels[:8, 16:] = (0, 255, 0)
    pixels[8:, :16] = (0, 0, 255)
    pixels[8:, 16:] = (255, 255, 255)
    header = b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", struct.pack(">2I5B", 32, 16, 8, 2, 0, 0, 0))
    compressed = zlib.compress(b"".join(b"\0" + row.tobytes() for row in pixels))
    return header, compressed, _chunk(b"IEND", b""), pixels


def _file(tmp_path, variant, code=6):
    head, data, end, pixels = _png_parts()
    e = _chunk(b"eXIf", _exif(code)[6:])
    other = _chunk(b"eXIf", _exif(3 if code != 3 else 6)[6:])
    legacy = _chunk(b"tEXt", b"exif\0" + _exif(3 if code != 3 else 6))
    bad_crc = e[:-1] + bytes([e[-1] ^ 1])
    idat = _chunk(b"IDAT", data)
    choices = {
        "early": e + idat,
        "legacy-late": idat + e,
        "no-exif": idat,
        "legacy-text-only": _chunk(b"tEXt", b"exif\0" + _exif(code)) + idat,
        "text-before-exif": legacy + e + idat,
        "early-duplicate": e + other + idat,
        "early-same": e + e + idat,
        "late-duplicate": e + idat + other,
        "late-same": e + idat + e,
        "between-idat": idat + e + _chunk(b"IDAT", b""),
        "bad-crc-early": bad_crc + idat,
        "bad-crc-late": idat + bad_crc,
        "text-overrides-early": e + legacy + idat,
        "text-overrides-late": e + idat + legacy,
        "text-not-exif": e + idat + _chunk(b"tEXt", b"exif\0garbage"),
    }
    path = tmp_path / "source.png"
    path.write_bytes(head + choices[variant] + end)
    return path, pixels


@pytest.mark.parametrize("code", [3, 6])
@pytest.mark.parametrize("variant", ["early", "legacy-late", "legacy-text-only", "text-before-exif"])
def test_single_png_exif_preserves_literal_display_and_crop(tmp_path, variant, code):
    p, pixels = _file(tmp_path, variant, code)
    expected = np.rot90(pixels, 2 if code == 3 else -1)
    ctx = load_context(p, composite_alpha=True, coordinate_frame="display")
    np.testing.assert_array_equal(np.asarray(ctx.visual_pil), expected)
    assert ctx.source_orientation["code"] == code
    w, h = expected.shape[:2][::-1]
    assert ctx.source_orientation["analyzed_size"] == [w, h]
    d = extract(p, modules=["stats"], coordinate_frame="display")
    assert (d.width, d.height) == (w, h)
    crop = _extract_from_source(str(p), modules=["stats", "colors"], crop=(0, 0, .5, .5), coordinate_frame="display")
    assert crop.region["box_pixels"] == [0, 0, w//2, h//2]
    reference = tmp_path / "reference.png"
    Image.fromarray(expected[:h//2, :w//2]).save(reference)
    assert crop.to_json()["modules"] == extract(reference, modules=["stats", "colors"]).to_json()["modules"]
    native = load_context(p, composite_alpha=True)
    np.testing.assert_array_equal(native.rgb, pixels)
    pairwise = load_context(p)
    np.testing.assert_array_equal(pairwise.rgb, pixels)


@pytest.mark.parametrize("variant,match", [
    ("early-duplicate", "duplicate PNG eXIf"),
    ("early-same", "duplicate PNG eXIf"),
    ("late-duplicate", "duplicate PNG eXIf"),
    ("late-same", "duplicate PNG eXIf"),
    ("between-idat", "eXIf chunk between image data"),
    ("bad-crc-early", "eXIf length or checksum"),
    ("bad-crc-late", "eXIf length or checksum"),
    ("text-overrides-early", "eXIf length or checksum"),
    ("text-overrides-late", "eXIf length or checksum"),
    ("text-not-exif", "does not match source PNG eXIf"),
])
def test_malformed_png_exif_display_only_refusal(tmp_path, monkeypatch, variant, match):
    p, pixels = _file(tmp_path, variant)
    if variant.startswith("bad-crc"):
        monkeypatch.setattr(ImageFile, "LOAD_TRUNCATED_IMAGES", True)
    for call in (lambda: extract(p, modules=["stats"], coordinate_frame="display"),
                 lambda: _extract_from_source(str(p), modules=["stats"], crop=(0,0,1,1), coordinate_frame="display")):
        with pytest.raises(ValueError, match=match):
            call()
    if variant != "text-not-exif":
        # The old native measurement and pairwise loader deliberately do not
        # apply EXIF or impose the new explicit-display validation.
        np.testing.assert_array_equal(load_context(p, composite_alpha=True).rgb, pixels)
        np.testing.assert_array_equal(load_context(p).rgb, pixels)


def test_explicit_display_exif_checks_real_cli_and_mcp(tmp_path):
    p, _ = _file(tmp_path, "late-duplicate")
    cli = subprocess.run([sys.executable,"-m","blindsight",str(p),"-m","stats","-f","json",
                          "--coordinate-frame","display"], capture_output=True, text=True)
    assert cli.returncode != 0 and not cli.stdout
    assert "duplicate PNG eXIf" in cli.stderr
    for name, extra in [("describe_image", {}), ("inspect_region", dict(x0=0,y0=0,x1=1,y1=1))]:
        request = dict(jsonrpc="2.0", id=1, method="tools/call",
                       params=dict(name=name, arguments=dict(source=str(p), modules=["stats"],
                                                           format="json", coordinate_frame="display", **extra)))
        c = subprocess.run([sys.executable,"-m","blindsight.mcp_server"], input=json.dumps(request)+"\n",
                           capture_output=True,text=True,check=True)
        result = json.loads(c.stdout)["result"]
        assert result["isError"] and "duplicate PNG eXIf" in result["content"][0]["text"]
    # Native pairwise public operation sees the same encoded pixels.
    _, _, _, pixels = _png_parts()
    reference = tmp_path / "canonical.png"
    Image.fromarray(pixels).save(reference)
    assert compare_images(p,p) == compare_images(reference,reference)


class _ReadGuard(BytesIO):
    active = False

    def read(self, size=-1):
        if self.active:
            assert 0 <= size <= 8, "metadata scan must not read raster or EXIF payload"
        return super().read(size)


def test_display_exif_header_scan_cursor_cap_and_no_payload_reads(tmp_path, monkeypatch):
    p, _ = _file(tmp_path, "legacy-late")
    with _ReadGuard(p.read_bytes()) as stream, Image.open(stream) as image:
        position = stream.tell()
        stream.active = True
        assert _png_display_exif_chunk(image) == (len(_exif(6))-6,
            struct.pack(">I", zlib.crc32(b"eXIf"+_exif(6)[6:])))
        assert stream.tell() == position
        monkeypatch.setattr("blindsight.context._MAX_PNG_METADATA_CHUNKS", 1)
        with pytest.raises(ValueError, match="EXIF metadata chunk cap"):
            _png_display_exif_chunk(image)
        assert stream.tell() == position


@pytest.mark.parametrize("kind", ["truncated-header", "truncated-payload"])
def test_display_exif_structural_source_bounds(tmp_path, kind):
    p, _ = _file(tmp_path, "legacy-late")
    raw = p.read_bytes()
    with BytesIO(raw) as stream, Image.open(stream) as image:
        position = stream.tell()
        start = raw.index(b"eXIf") - 4
        stream.truncate(start + (3 if kind == "truncated-header" else 9))
        with pytest.raises(ValueError, match="truncated PNG EXIF"):
            _png_display_exif_chunk(image)
        assert stream.tell() == position


def test_display_exif_requires_open_source_for_verification(tmp_path):
    p, _ = _file(tmp_path, "early")
    with Image.open(p) as image:
        image.load()
        with pytest.raises(ValueError, match="EXIF source metadata unavailable"):
            _png_display_exif_chunk(image)
