"""The experimental palette is opt-in, bounded and uses the selected visual view."""

from __future__ import annotations

import json
from pathlib import Path

import jsonschema
import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageOps, features

from blindsight import extract
from blindsight import mcp_server
from blindsight.cli import main
from blindsight.extractor import resolve_modules, SelectionError
from blindsight.mcp_schemas import OUTPUT_SCHEMAS
from blindsight.modules import indexed_color, load_registry


def _data(path, **kwargs):
    d = extract(str(path), modules=["indexed_color"], **kwargs)
    result = d.get("indexed_color")
    assert result.available, result.note
    return result.data


def _validate(data):
    assert data["experimental"] is True
    width, height = data["width"], data["height"]
    assert width >= 1 and height >= 1 and width * height <= 475
    assert max(data["sample_size"]) <= 320
    assert len(data["grid"]) == height
    assert all(len(row) == width for row in data["grid"])
    palette = data["palette"]
    assert 1 <= len(palette) <= 12
    assert [entry["code"] for entry in palette] == list("abcdefghijkl"[:len(palette)])
    assert set("".join(data["grid"])) == {entry["code"] for entry in palette}
    colors = [tuple(bytes.fromhex(entry["hex"][1:])) for entry in palette]
    assert sorted(colors, key=lambda c: (299*c[0]+587*c[1]+114*c[2], c)) == colors
    assert len("\n".join(indexed_color.render(data)).encode("ascii")) <= 1650
    assert len(json.dumps(data, separators=(",", ":"), ensure_ascii=True).encode("ascii")) <= 4096


@pytest.fixture
def scene(tmp_path):
    p = tmp_path / "scene.png"
    im = Image.new("RGB", (160, 80), "#ffffff")
    dr = ImageDraw.Draw(im)
    dr.rectangle((0, 0, 79, 79), fill="#002b5c")
    dr.rectangle((80, 0, 159, 39), fill="#ff9933")
    im.save(p)
    return p


def test_opt_in_and_no_implicit_module_execution(scene, monkeypatch):
    registry = load_registry()
    assert indexed_color in registry and indexed_color not in resolve_modules(registry, None, "opencv")
    assert _data(scene)["experimental"]
    monkeypatch.setattr(indexed_color, "run", lambda _: pytest.fail("unexpected default indexed_color execution"))
    descriptor = extract(str(scene))
    assert "indexed_color" not in descriptor.to_json()["modules"]
    assert "[Indexed color" not in descriptor.to_text()
    with pytest.raises(SelectionError):
        extract(str(scene), modules=["ascii"])


def test_known_full_grid_and_duplicate_runs(scene, tmp_path):
    first = _data(scene)
    _validate(first)
    assert first == _data(scene)
    # BOX samples may blend colors on cell boundaries. The original colors
    # still occur in interior cells; do not claim exact source swatches.
    codes = {v["hex"]: v["code"] for v in first["palette"]}
    assert first["height"] == 15 and first["width"] == 31
    assert first["grid"][0].startswith(codes["#002b5c"]*15)
    assert first["grid"][0].endswith(codes["#ff9933"]*15)
    assert first["grid"][-1].endswith(codes["#ffffff"]*15)
    assert len(codes) > 3
    # Exactly aligned sample cells do not mix the three source colors.
    p = tmp_path / "aligned.png"
    im = Image.new("RGB", (31, 15), "#ffffff")
    im.paste("#002b5c", (0, 0, 15, 15))
    im.paste("#ff9933", (15, 0, 31, 7))
    im.save(p)
    data = _data(p);_validate(data)
    assert [v["hex"] for v in data["palette"]] == ["#002b5c", "#ff9933", "#ffffff"]
    assert data["grid"] == ["a"*15+"b"*16]*7 + ["a"*15+"c"*16]*8


@pytest.mark.parametrize("size", [(1, 1), (1, 3000), (3000, 1), (2, 1600), (1600, 2),
                                  (77, 79), (500, 200), (1800, 900)])
def test_grid_byte_bounds_and_deterministic_extreme_sizes(tmp_path, size):
    rng = np.random.default_rng(279651)
    p = tmp_path / "random.png"
    Image.fromarray(rng.integers(0, 256, (size[1], size[0], 3), dtype=np.uint8)).save(p)
    data = _data(p)
    _validate(data)
    assert data == _data(p)
    assert "source" not in data


@pytest.mark.parametrize("mode,color,hex_value", [("RGB", (51, 102, 153), "#336699"),
                                                ("L", 128, "#808080"),
                                                ("1", 1, "#ffffff")])
def test_single_color_and_grayscale(tmp_path, mode, color, hex_value):
    p = tmp_path / "one.png"
    Image.new(mode, (17, 12), color).save(p)
    data = _data(p);_validate(data)
    assert [v["hex"] for v in data["palette"]] == [hex_value]
    assert set("".join(data["grid"])) == {"a"}


def test_white_matte_and_hidden_rgb(tmp_path):
    a, b, m = (tmp_path / name for name in ("a.png", "b.png", "matte.png"))
    im = Image.new("RGBA", (64, 32), (200, 50, 10, 0))
    im.paste((10, 80, 100, 128), (20, 0, 64, 32))
    im.save(a)
    matte = Image.new("RGB", im.size, "white")
    matte.paste(im, mask=im.getchannel("A"));matte.save(m)
    im.paste((255, 0, 255, 0), (0, 0, 20, 32));im.save(b)
    assert _data(a) == _data(b) == _data(m)
    assert "transparency composited on white" in extract(str(a), modules=["indexed_color"]).to_text()


def test_palette_transparency_and_alpha(tmp_path):
    p, ref = tmp_path / "palette.png", tmp_path / "ref.png"
    im = Image.new("P", (40, 30), 0)
    im.putpalette([255, 0, 255, 10, 80, 100] + [0]*762)
    im.paste(1, (10, 0, 40, 30));im.save(p, transparency=bytes([0, 128]))
    with Image.open(p) as loaded:
        rgba = loaded.convert("RGBA")
        matte = Image.new("RGB", rgba.size, "white")
        matte.paste(rgba, mask=rgba.getchannel("A"));matte.save(ref)
    assert _data(p) == _data(ref)


def test_exif_native_display_and_crop(tmp_path):
    image = Image.new("RGB", (100, 60), "#ff8800")
    image.paste("#1122cc", (0, 0, 30, 60))
    p = tmp_path / "orientation.jpg"
    exif = Image.Exif();exif[274] = 6
    image.save(p, quality=95, exif=exif)
    ref = tmp_path / "display.png"
    with Image.open(p) as loaded:
        displayed = ImageOps.exif_transpose(loaded).convert("RGB");displayed.save(ref)
    assert _data(p, coordinate_frame="display") == _data(ref)
    assert _data(p) != _data(ref)
    crop = mcp_server._extract_from_source(str(p), modules=["indexed_color"],
                                            coordinate_frame="display", crop=(.1,.1,.8,.8))
    box = tuple(crop.region["box_pixels"])
    c = tmp_path / "crop.png";displayed.crop(box).save(c)
    assert crop.get("indexed_color").data == _data(c)
    assert crop.to_json()["region"]["requested_frame"] == "display"


def test_frame_selection_and_conflicting_options(tmp_path):
    a = Image.new("RGB", (32, 24), "#ff0000")
    b = Image.new("RGB", (32, 24), "#0000ff")
    g = tmp_path / "frames.gif";a.save(g, save_all=True, append_images=[b], duration=100)
    assert _data(g)["palette"][0]["hex"] == "#ff0000"
    assert _data(g, frame_index=1)["palette"][0]["hex"] == "#0000ff"
    assert "frame" in extract(str(g), modules=["indexed_color"], frame_index=1).to_text().lower()
    with pytest.raises(ValueError):
        _data(g, frame_index=1, coordinate_frame="display")
    with pytest.raises(ValueError):
        _data(g, frame_index=9)


def test_profile_conversion_shared_view(tmp_path):
    if not features.check("littlecms2"):
        pytest.skip("Pillow ImageCms is unavailable")
    from PIL import ImageCms
    import struct
    profile = bytearray(ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes())
    tags = {bytes(profile[o:o+4]): o for o in range(132, 132+12*struct.unpack_from(">I", profile,128)[0],12)}
    for a, b in ((b"rXYZ",b"gXYZ"),(b"rTRC",b"gTRC")):
        i,j=tags[a]+4,tags[b]+4
        profile[i:i+8],profile[j:j+8]=profile[j:j+8],profile[i:i+8]
    profile[84:100]=b"\0"*16
    p=tmp_path/"tagged.png"
    Image.new("RGB",(32,24),(153,0,0)).save(p,icc_profile=bytes(profile))
    assert _data(p)["palette"][0]["hex"] == "#990000"
    assert _data(p,color_mode="icc-srgb")["palette"][0]["hex"] == "#009900"
    assert "converted to 8-bit sRGB" in extract(str(p),modules=["indexed_color"],color_mode="icc-srgb").to_text()
    p2=tmp_path/"untagged.png";Image.new("RGB",(12,12),"white").save(p2)
    with pytest.raises(ValueError):
        _data(p2,color_mode="icc-srgb")


def test_text_budget_never_truncates_the_grid(scene):
    d = extract(str(scene), modules=["indexed_color"])
    long = d.to_text()
    assert all("  "+line in long for line in indexed_color.render(d.get("indexed_color").data))
    assert d.to_text(max_chars=len(long)) == long
    smaller = d.to_text(max_chars=len(long)-1)
    assert "omitted complete sections (budget): indexed_color (available)" in smaller
    assert "Indexed RGB" not in smaller and "[Indexed color" not in smaller
    with pytest.raises(ValueError):
        d.to_text(max_chars=1)


def test_cap_refuses_whole_section(scene, monkeypatch):
    monkeypatch.setattr(indexed_color, "_MAX_BODY_BYTES", 1)
    d = extract(str(scene), modules=["indexed_color"])
    r = d.get("indexed_color")
    assert not r.available and r.data == {} and "budget" in r.note
    assert "Indexed RGB" not in d.to_text()


def test_cli_mcp_and_descriptor_schema(scene, capsys):
    d = extract(str(scene), modules=["indexed_color"])
    assert main([str(scene), "-m", "indexed_color", "-f", "json"]) == 0
    assert json.loads(capsys.readouterr().out) == d.to_json()
    assert main([str(scene), "-m", "indexed_color"]) == 0
    assert capsys.readouterr().out.rstrip("\n") == d.to_text()
    args = {"source": str(scene), "modules":["indexed_color"],"format":"json"}
    descriptor = mcp_server._extract_from_source(**{k:v for k,v in args.items() if k!="format"})
    assert descriptor.to_json() == d.to_json()
    jsonschema.validate(descriptor.to_json(), OUTPUT_SCHEMAS["describe_image"])
    assert mcp_server._probe_module(indexed_color) == (True, "opt-in experimental lossy RGB grid")


def test_shared_decoder_once(scene, monkeypatch):
    opened = []
    original = Image.open
    def capture(*args, **kwargs):
        opened.append(args[0])
        return original(*args, **kwargs)
    monkeypatch.setattr(Image, "open", capture)
    d = extract(str(scene), modules=["stats", "indexed_color"])
    assert d.get("indexed_color").available
    assert len(opened) == 1


def test_apng_selected_and_partial_overlap_refusal(tmp_path):
    a = Image.new("RGBA", (48, 40), (255, 0, 0, 255))
    b = Image.new("RGBA", (48, 40), (0, 0, 255, 128))
    p = tmp_path / "frames.png"
    a.save(p, save_all=True, append_images=[b], duration=100, blend=0, disposal=0)
    ref = tmp_path / "ref.png";b.save(ref)
    assert _data(p)["palette"][0]["hex"] == "#ff0000"
    assert _data(p,frame_index=1) == _data(ref)
    crop = mcp_server._extract_from_source(str(p),modules=["indexed_color"],
                                           frame_index=1,crop=(.1,.1,.9,.9))
    b.crop(tuple(crop.region["box_pixels"])).save(ref)
    assert crop.get("indexed_color").data == _data(ref)
    p2 = tmp_path / "over.png"
    a.save(p2,save_all=True,append_images=[b],duration=100,blend=[0,1],disposal=[0,0])
    with pytest.raises(ValueError,match="partial-alpha OVER"):
        _data(p2,frame_index=1)


def test_animation_webp_lossless(tmp_path):
    if not features.check("webp"):
        pytest.skip("Pillow WebP unavailable")
    a = Image.new("RGB",(42,30),"#ff0000")
    b = Image.new("RGB",(42,30),"#0000ff")
    p = tmp_path/"animated.webp"
    a.save(p,save_all=True,append_images=[b],duration=100,lossless=True)
    assert _data(p,frame_index=1)["palette"][0]["hex"] == "#0000ff"
    assert _data(p)["palette"][0]["hex"] == "#ff0000"
