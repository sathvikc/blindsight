"""Thin open strokes should not become fabricated closed shape evidence."""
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
