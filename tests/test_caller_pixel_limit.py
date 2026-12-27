"""A lower caller-configured Pillow limit must apply consistently."""
from pathlib import Path

import pytest
from PIL import Image, PngImagePlugin
from blindsight import find_occurrences, measure_viewport_overlap

ROOT = Path(__file__).resolve().parents[1]
FIRST = ROOT / "examples/viewport-overlap/first.png"
SECOND = ROOT / "examples/viewport-overlap/second.png"


@pytest.fixture
def crops(tmp_path):
    query = tmp_path / "query.png"
    reference = tmp_path / "smaller.png"
    with Image.open(FIRST) as im:
        im.crop((20, 60, 180, 220)).save(query)
        im.crop((20, 60, 120, 160)).save(reference)
    return query, reference


@pytest.mark.parametrize("case", ["viewport", "reference", "query", "both"])
def test_stricter_warning_limit_refuses_before_png_load(monkeypatch, crops, case):
    query, smaller = crops
    fn, args, area = {
        "viewport": (measure_viewport_overlap, (FIRST, SECOND), 1024 * 720),
        "reference": (find_occurrences, (query, FIRST), 1024 * 720),
        "query": (find_occurrences, (query, smaller), 160 * 160),
        "both": (find_occurrences, (query, query), 160 * 160),
    }[case]
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", None)
    unrestricted = fn(*args)
    for limit in (area, area + 1):
        monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", limit)
        assert fn(*args) == unrestricted

    def unexpected_load(*args, **kwargs):
        pytest.fail("PNG load requested before caller's pixel limit refusal")

    monkeypatch.setattr(PngImagePlugin.PngImageFile, "load", unexpected_load)
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", area - 1)
    with pytest.warns(Image.DecompressionBombWarning), pytest.raises(ValueError, match=f"image exceeds {area - 1} pixels"):
        fn(*args)
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", (area - 1) // 2)
    with pytest.raises(Image.DecompressionBombError):
        fn(*args)


def test_own_cap_and_dimension_abstention_precede_shared_warning_guard(monkeypatch, tmp_path, crops):
    query, _ = crops
    small = tmp_path / "small.png"
    wide = tmp_path / "wide.png"
    Image.new("RGB", (159, 200)).save(small)
    Image.new("RGB", (257, 20)).save(wide)
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 159 * 200 - 1)
    with pytest.warns(Image.DecompressionBombWarning):
        assert measure_viewport_overlap(small, small)["reason"] == "input_cap"
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 160 * 160 - 1)
    with pytest.warns(Image.DecompressionBombWarning):
        assert find_occurrences(wide, query)["reason"] == "input_cap"
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 1024 * 720 - 1)
    with pytest.warns(Image.DecompressionBombWarning):
        assert measure_viewport_overlap(FIRST, small)["reason"] == "different_dimensions"
