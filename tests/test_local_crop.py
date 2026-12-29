"""Public local crop parity with the existing MCP region contract."""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

import pytest
import numpy as np
from PIL import Image

from blindsight import extract
from blindsight.cli import main
from blindsight.extractor import SelectionError
from blindsight.mcp_server import _handle_tools_call, _generated_path_error, SourceError

ROOT = Path(__file__).resolve().parents[1]


def _source(tmp_path, kind):
    if kind == "display":
        return ROOT / "examples/display-coordinates/order-encoded.jpg", {"coordinate_frame": "display"}, ["source_orientation"]
    if kind == "icc":
        return ROOT / "examples/icc-color/swapped.png", {"color_mode": "icc-srgb"}, ["color_view"]
    if kind == "page":
        path = tmp_path / "pages.tif"
        Image.new("RGB", (20, 25), "red").save(
            path, save_all=True, append_images=[Image.new("RGB", (37, 33), "blue")]
        )
        return path, {"page_index": 1}, ["source_page"]
    if kind == "frame":
        path = tmp_path / "frames.gif"
        Image.new("RGB", (40, 30), "red").save(
            path, save_all=True, append_images=[Image.new("RGB", (40, 30), "blue")],
            duration=[50, 70],
        )
        return path, {"frame_index": 1}, ["source_frame"]
    if kind == "gray16":
        path = tmp_path / "gray.png"
        Image.fromarray(np.arange(40 * 30, dtype=np.uint16).reshape(30, 40) * 50).save(path)
    else:
        path = tmp_path / "alpha.png"
        image = Image.new("RGBA", (40, 30), (10, 30, 40, 90))
        image.paste((250, 90, 50, 255), (20, 0, 40, 30))
        image.save(path)
    return path, {}, []


@pytest.mark.parametrize("kind", ["display", "icc", "page", "frame", "gray16", "alpha"])
def test_local_crop_entrypoint_parity(tmp_path, capsys, kind):
    path, options, provenance = _source(tmp_path, kind)
    box = (.125, .2, .75, .85)
    modules = ["stats", "colors", "exif"]
    expected = extract(path, modules=modules, crop=box, **options)
    assert expected.region["box_pixels"] == [
        round(v * w) for v, w in zip(box, [expected.region["original_width"], expected.region["original_height"]] * 2)
    ]
    for field in provenance:
        assert expected.to_json()[field]
    assert expected.source.startswith(str(path) + " [region")
    args = dict(source=str(path), modules=modules, format="json", **options,
                **dict(zip(("x0", "y0", "x1", "y1"), box)))
    result = _handle_tools_call({"name": "inspect_region", "arguments": args}, structured=True)
    assert json.loads(result["content"][0]["text"]) == result["structuredContent"] == expected.to_json()
    argv = [str(path), "--crop", *map(str, box), "-m", ",".join(modules), "-f", "json"]
    for key, value in options.items():
        argv += ["--" + key.replace("_", "-"), str(value)]
    assert main(argv) == 0
    assert json.loads(capsys.readouterr().out) == expected.to_json()
    argv[argv.index("json")] = "text"
    assert main(argv) == 0
    assert capsys.readouterr().out.rstrip("\n") == expected.to_text().rstrip("\n")


@pytest.mark.parametrize("crop", [
    "0123", [0, 0, 1], [0, 0, 1, 1, 1], {0: 0, 1: 0, 2: 1, 3: 1},
    (False, 0, 1, 1), (float("nan"), 0, 1, 1), (0, 0, float("inf"), 1),
    (-.1, 0, 1, 1), (0, .8, 1, .2), (0, 0, 0, 1),
])
def test_crop_rejects_before_path_conversion(crop):
    class Unopened(os.PathLike):
        def __fspath__(self):
            pytest.fail("invalid crop reached path conversion")
    with pytest.raises(SelectionError):
        extract(Unopened(), modules=["stats"], crop=crop)


def test_local_crop_preserves_pathlike_and_file(tmp_path):
    path = tmp_path / "é [quote'].png"
    Image.new("RGB", (20, 24), "white").save(path)
    original = path.read_bytes()
    class Once(os.PathLike):
        calls = 0
        def __fspath__(self):
            self.calls += 1
            assert self.calls == 1
            return str(path)
    value = Once()
    actual = extract(value, modules=["stats"], crop=[0, 0, .5, .5])
    assert actual.source.startswith(str(path) + " [region")
    assert value.calls == 1 and path.read_bytes() == original
    with pytest.raises(ValueError, match="smaller than 4x4"):
        extract(path, modules=["stats"], crop=(0, 0, .01, .01))


def test_crop_is_local_only(monkeypatch):
    import urllib.request
    def fail(*args, **kwargs):
        pytest.fail("local extraction must not fetch network data")
    monkeypatch.setattr(urllib.request, "urlopen", fail)
    with pytest.raises(FileNotFoundError):
        extract("https://example.invalid/no.png", modules=["stats"], crop=(0, 0, 1, 1))


@pytest.mark.parametrize("option", [
    ["--locate-in", "ref.png"], ["--compare-to", "ref.png"],
    ["--find-occurrences-in", "ref.png"], ["--overlap-with", "ref.png"],
    ["--measure-color", "#ffffff"], ["--map-region", "0", "0", "1", "1"],
    ["--measure-retention", "0", "0", "1", "1"],
])
def test_cli_crop_disallows_other_operations_before_io(option, capsys):
    with pytest.raises(SystemExit) as exc:
        main(["missing.png", "--crop", "0", "0", "1", "1", *option])
    assert exc.value.code == 2
    assert "not allowed" in capsys.readouterr().err


def test_cli_bad_crop_and_small_crop(tmp_path, capsys):
    assert main(["missing.png", "--crop", "nan", "0", "1", "1"]) == 2
    assert "x0 must be a number" in capsys.readouterr().err
    path = tmp_path / "small.png"
    Image.new("RGB", (10, 10), "white").save(path)
    assert main([str(path), "--crop", "0", "0", ".1", ".1", "-m", "stats"]) == 1
    assert "smaller than 4x4" in capsys.readouterr().err


def test_local_crop_error_hides_only_generated_name_and_cleans(tmp_path, monkeypatch):
    import blindsight.extractor as extractor
    scratch = tmp_path / "temporary"
    scratch.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(scratch))
    path = tmp_path / "caller.png"
    Image.new("RGB", (20, 20), "white").save(path)
    def fail(generated, *args, **kwargs):
        raise ValueError(f"bad generated file {generated!r}; keep {path!r}")
    monkeypatch.setattr(extractor, "extract_selected", fail)
    with pytest.raises(ValueError, match="temporary image") as error:
        extract(path, modules=["stats"], crop=(0, 0, .5, .5))
    assert "blindsight-crop-" not in str(error.value)
    assert str(path) in str(error.value) and not list(scratch.iterdir())


def test_unusual_generated_error_shapes():
    p = "/tmp/temporary.png"
    for error in (SourceError(p), KeyError(p, "another value"), SelectionError(p)):
        masked = _generated_path_error(error, [p])
        assert isinstance(masked, SourceError)
        assert p not in str(masked) and "<temporary image>" in str(masked)


def test_display_crop_refuses_inconsistent_transformed_dimensions(monkeypatch, tmp_path):
    """Never report a crop in a differently sized visual frame."""
    from blindsight import crop_extraction
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(scratch))
    source = ROOT / "examples/display-coordinates/order-encoded.jpg"
    monkeypatch.setattr(crop_extraction, "orient_visual",
                        lambda raster, metadata: raster)  # decoder forgot the 90° rotate
    with pytest.raises(ValueError, match="display transform dimensions"):
        extract(source, modules=["stats"], crop=(0, 0, .5, .5),
                coordinate_frame="display")
    assert not list(scratch.iterdir())
    args = {"source": str(source), "modules": ["stats"], "x0": 0, "y0": 0,
            "x1": .5, "y1": .5, "coordinate_frame": "display", "format": "json"}
    result = _handle_tools_call({"name": "inspect_region", "arguments": args},
                                structured=True)
    assert result["isError"] and "display transform dimensions" in result["content"][0]["text"]
    assert not list(scratch.iterdir())


def test_inline_crop_cleans_both_temps_after_transient_unlink_failure(monkeypatch, tmp_path):
    """A failed early removal must not abandon the generated crop."""
    import base64
    import io
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(scratch))
    image = io.BytesIO()
    Image.new("RGB", (20, 20), "white").save(image, format="PNG")
    source = base64.b64encode(image.getvalue()).decode()
    real_unlink = os.unlink
    denied = False

    def fail_once(path, *args, **kwargs):
        nonlocal denied
        if not denied and str(path).endswith(".img"):
            denied = True
            raise PermissionError(f"transient removal error for {path!r}")
        return real_unlink(path, *args, **kwargs)

    monkeypatch.setattr(os, "unlink", fail_once)
    args = {"source": source, "modules": ["stats"], "x0": 0, "y0": 0,
            "x1": .5, "y1": .5, "format": "json"}
    result = _handle_tools_call({"name": "inspect_region", "arguments": args},
                                structured=True)
    text = result["content"][0]["text"]
    assert denied and result["isError"] and "<temporary image>" in text
    assert "blindsight-" not in text and not list(scratch.iterdir())
