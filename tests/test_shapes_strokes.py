"""Precision-biased abstention on elongated, weakly classified contours."""
from PIL import Image, ImageDraw
import pytest
from blindsight import extract

@pytest.mark.parametrize("endpoints", [
    ((50, 160), (580, 160)),
    ((240, 30), (240, 450)),
    ((40, 40), (570, 430)),
])
def test_thin_stroke_abstains(tmp_path, endpoints):
    image = Image.new("RGB", (630, 480), "white")
    ImageDraw.Draw(image).line(endpoints, fill="black", width=3)
    path = tmp_path / "stroke.png"
    image.save(path)
    result = extract(str(path), modules=["shapes"]).get("shapes")
    assert result.available
    assert result.data["count"] == 0

def test_closed_elongated_rectangle_retained(tmp_path):
    image = Image.new("RGB", (630, 480), "white")
    ImageDraw.Draw(image).rectangle((50,150,580,205), fill="black")
    path = tmp_path / "rectangle.png"
    image.save(path)
    result = extract(str(path), modules=["shapes"]).get("shapes")
    assert result.available
    assert any(s["shape"] == "rectangle" for s in result.data["shapes"])


@pytest.mark.parametrize("width, expected_count", [(3, 0), (30, 0), (40, 0), (55, 1)])
def test_same_raster_stroke_and_filled_bar(tmp_path, width, expected_count):
    """Identical pixels cannot reveal whether the author drew a stroke or bar."""
    line = Image.new("RGB", (630, 480), "white")
    rectangle = line.copy()
    ImageDraw.Draw(line).line(((50, 174), (580, 174)), fill="black", width=width)
    top = 174 - (width - 1) // 2
    ImageDraw.Draw(rectangle).rectangle((50, top, 580, top + width - 1), fill="black")
    assert line.tobytes() == rectangle.tobytes()

    results = []
    for name, image in (("line", line), ("rectangle", rectangle)):
        path = tmp_path / f"{name}.png"
        image.save(path)
        result = extract(str(path), modules=["shapes"]).get("shapes")
        assert result.available
        assert result.data["count"] == expected_count
        results.append(result.data)
    assert results[0] == results[1]
    if expected_count:
        assert results[0]["shapes"][0]["shape"] == "rectangle"
