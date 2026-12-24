"""End-to-end evidence checks using original, unlabeled diagram rasters."""

from __future__ import annotations

import json
import random

import pytest
from PIL import Image, ImageDraw, ImageOps

from blindsight import extract
from blindsight.cli import main
from blindsight.modules import diagram


def scene(tmp_path, kind="arrow", width=3, invert=False):
    im = Image.new("RGB", (560, 180), "white")
    draw = ImageDraw.Draw(im)
    for x in (25, 230, 435):
        draw.rectangle((x, 50, x + 100, 130), outline="black", width=width)
    draw.line([(125, 90), (230, 90)], "black", width)
    draw.line([(330, 90), (435, 90)], "black", width)
    if kind == "arrow":
        for x in (230, 435):
            draw.polygon([(x, 90), (x - 20, 82), (x - 20, 98)], "black")
    elif kind == "break":
        draw.rectangle((176, 80, 182, 100), fill="white")
    elif kind == "stub":
        draw.line([(177, 22), (177, 90)], "black", width)
    elif kind == "dot":
        draw.ellipse((212, 82, 228, 98), fill="black")
    if invert:
        im = ImageOps.invert(im)
    path = tmp_path / "input.png"
    im.save(path)
    return str(path)


@pytest.mark.parametrize("width", [1, 2, 3, 4, 5])
@pytest.mark.parametrize("invert", [True, False])
def test_paths_have_ordered_witnesses(tmp_path, width, invert):
    path = scene(tmp_path, width=width, invert=invert)
    d = extract(path, modules=["diagram"])
    graph = d.to_json()["modules"]["diagram"]["data"]
    assert len(graph["nodes"]) == 3
    assert graph["nodes"][0]["box"] == [25 / 560, 50 / 180, 126 / 560, 131 / 180]
    assert d.diagram_path(0, 2) == [0, 1]
    assert d.diagram_path(2, 0) is None
    assert d.diagram_path(2, 0, directed=False) == [1, 0]
    assert d.diagram_path(0, 0) == []
    with pytest.raises(ValueError):
        d.diagram_path(-1, 1)
    assert "#0 --> #1" in d.to_text()
    assert d.to_json() == extract(path, modules=["diagram"]).to_json()


@pytest.mark.parametrize("kind", ["break", "stub", "dot", "plain"])
def test_no_unsupported_arrows(tmp_path, kind):
    d = extract(scene(tmp_path, kind), modules=["diagram"])
    assert d.get("diagram").available
    assert d.diagram_path(0, 2) is None
    assert not any(e["heads"] for e in d.get("diagram").data["links"])
    assert d.diagram_path(1, 2, directed=False) is not None
    if kind in ("break", "stub"):
        assert d.diagram_path(0, 1, directed=False) is None
        assert d.get("diagram").data["rejected"]


def test_unavailable_and_absent_are_distinct(tmp_path, monkeypatch):
    path = scene(tmp_path)
    monkeypatch.setattr(diagram, "cv2", None)
    d = extract(path, modules=["stats", "diagram"])
    assert d.get("stats").available
    assert not d.get("diagram").available
    assert "opencv" in d.get("diagram").note
    assert d.diagram_path(0, 1) is None
    assert extract(path, modules=["stats"]).diagram_path(0, 1) is None


def test_large_chain_and_non_diagram(tmp_path):
    path = tmp_path / "row.png"
    im = Image.new("L", (1500, 100), 255)
    draw = ImageDraw.Draw(im)
    for i in range(20):
        x = 5 + 75 * i
        draw.rectangle((x, 14, x + 41, 74), outline=0, width=2)
        if i:
            draw.line([(x - 34, 44), (x, 44)], 0, 2)
    im.save(path)
    d = extract(str(path), modules=["diagram"])
    assert d.diagram_path(19, 0, directed=False) == list(reversed(range(19)))
    for size in [(1, 1), (200, 3), (700, 230)]:
        Image.new("L", size, 0).save(path)
        assert extract(str(path), modules=["diagram"]).get("diagram").data == {
            "nodes": [],
            "links": [],
            "rejected": {},
        }


@pytest.mark.parametrize("seed", range(6))
def test_multiple_bends_and_lost_evidence(tmp_path, seed):
    rng = random.Random(seed)
    im = Image.new("L", (770, 420), 255)
    draw = ImageDraw.Draw(im)
    w = rng.choice([1, 3, 5])
    for x, y in [(28, 58), (650, 320)]:
        draw.rectangle((x, y, x + 95, y + 45), outline=0, width=w)
    col = rng.randint(180, 300)
    draw.line(
        [(123, 80), (col, 80), (col, 220), (510, 220), (510, 340), (650, 340)],
        0,
        w,
        joint="curve",
    )
    path = tmp_path / "elbows.png"
    im.save(path)
    d = extract(str(path), modules=["diagram"])
    assert d.diagram_path(0, 1, directed=False) == [0]
    link = d.get("diagram").data["links"][0]
    assert len(link["path"]) == 6
    for (x, y), (u, v) in zip(link["path"], link["path"][1:]):
        assert (x == u) != (y == v)
        assert im.getpixel((int((x + u) * 385), int((y + v) * 210))) == 0
    draw.rectangle((col - 8, 120, col + 8, 140), fill=255)
    im.save(path)
    assert not extract(str(path), modules=["diagram"]).get("diagram").data["links"]


def test_cli_matches_python(tmp_path, capsys):
    path = scene(tmp_path)
    assert main([path, "-m", "diagram", "-f", "json"]) == 0
    assert (
        json.loads(capsys.readouterr().out)
        == extract(path, modules=["diagram"]).to_json()
    )
