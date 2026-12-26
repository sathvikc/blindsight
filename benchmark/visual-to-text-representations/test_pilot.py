"""Proof checks for the offline pilot's provenance, grid geometry, and scoring."""

from __future__ import annotations

from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
from re import search

import numpy as np
from PIL import Image
import pytest

from generate import ARMS, frozen_inputs, packet_text, plan, render_case
from prepare import HERE, canonical, read_json, synthetic
from represent import ascii_art, decode_palette, edge_art, grid_size, palette_grid
from score import read_answers, score


def test_display_orientation_and_composite_on_white():
    source = Image.new("RGBA", (4, 3), (17, 41, 200, 0))
    source.putpixel((0, 0), (0, 0, 0, 255))
    source.getexif()[274] = 6
    result = canonical(source)
    assert result.size == (3, 4)
    assert result.getpixel((2, 0)) == (0, 0, 0)
    assert result.getpixel((0, 0)) == (255, 255, 255)
    assert result.info == {}


def test_palette_is_exact_for_aligned_flat_colors():
    image = Image.new("RGB", (310, 150), "red")
    image.paste("blue", (150, 0, 310, 150))
    result, error = palette_grid(image)
    width, height = grid_size(image.size, 475, 1)
    # Parse the public legend without using the encoder's internal mapping.
    legend = {word[0]: tuple(bytes.fromhex(word[3:9])) for word in result.header.split()
              if "=#" in word}
    reconstructed = decode_palette(result.rows, legend)
    assert reconstructed.shape == (height, width, 3)
    assert error == 0
    assert np.all(reconstructed[:, :width // 2] == (255, 0, 0))
    assert np.all(reconstructed[:, width // 2:] == (0, 0, 255))


def test_ascii_cell_aspect_and_blank_edges():
    blank = synthetic("blank")
    art, error = ascii_art(blank)
    width = len(art.rows[0])
    height = len(art.rows)
    assert abs(width / (height * 2) - 1) < 0.05
    assert set("".join(art.rows)) == {" "} and error == 0
    edge, metrics = edge_art(blank)
    assert set("".join(edge.rows)) == {"."}
    assert metrics["edge_pixels_at_working_scale"] == 0
    assert metrics["edge_pixel_retention_fraction"] is None
    positive, metrics = edge_art(synthetic("mouth_upturned"))
    assert "#" in "".join(positive.rows)
    assert 0.75 < metrics["edge_pixel_retention_fraction"] < 1


def test_frozen_rasters_and_packet_rotation():
    frozen = frozen_inputs()
    labels = read_json(HERE / "labels.json")
    assert len(frozen) == len(labels) == 16
    assert len({entry["rgb_sha256"] for entry in frozen.values()}) == 16
    packets, key = plan(labels)
    assert len(packets) == 4
    seen = defaultdict(set)
    all_letters = defaultdict(set)
    for items, book in zip(packets, key.values()):
        assert {item["case"] for item in items} == frozen.keys()
        assert Counter(row["correct"] for row in book.values()) == dict.fromkeys("ABCD", 4)
        counts = Counter(row["arm"] for row in book.values() if row["stratum"] != "control")
        assert set(counts) == set(ARMS) and sorted(counts.values()) == [2, 3, 3, 3, 3]
        for item in items:
            row = book[item["item"]]
            seen[row["case"]].add(row["arm"])
            all_letters[row["case"]].add(row["correct"])
            correct_index = "ABCD".index(row["correct"])
            assert item["choices"][correct_index] == labels[row["case"]]["answer"]
        payloads = {case: {arm: "neutral evidence" for arm in ARMS} for case in frozen}
        assert not search(r"\br\d{2}\b|https://|\.png\b", packet_text(items, payloads))
    assert all(len(arms) == 4 for arms in seen.values())
    assert all(letters == set("ABCD") for letters in all_letters.values())
    for case, record in frozen.items():
        fixture = HERE / "inputs" / f"{case}.png"
        assert sha256(fixture.read_bytes()).hexdigest() == record["png_sha256"]


def test_determinism_and_literal_ablation():
    case = "r06"
    path = HERE / "inputs" / f"{case}.png"
    reference = frozen_inputs()[case]
    first, stats, _ = render_case(path, reference)
    second, metrics, _ = render_case(path, reference)
    assert first == second and stats == metrics
    assert first["json_palette"] == first["json"] + "\n" + first["palette"]
    assert not search(r"https://|\.png\b|\"source\"|\"ocr\"", first["json_palette"])


def test_scoring_and_validation(tmp_path: Path):
    _, key = plan(read_json(HERE / "labels.json"))
    exact = {packet: {item: value["correct"] for item, value in values.items()}
             for packet, values in key.items()}
    result = score(key, exact)
    assert result["primary"]["correct"] == 56
    assert result["controls"]["correct"] == 8
    assert result["json_palette_vs_json_same_cases"]["both_correct"] > 0
    assert result["json_palette_vs_json_same_cases"]["baseline_only_correct"] == 0
    assert result["json_palette_vs_palette_same_cases"]["combined_only_correct"] == 0
    response = tmp_path / "packet-1.json"
    response.write_text('{"1":"A","1":"B"}', encoding="ascii")
    with pytest.raises(ValueError, match="duplicate"):
        read_answers(response, key["packet-1"])
    response.write_text('{"1":"A"}', encoding="ascii")
    with pytest.raises(ValueError, match="exactly"):
        read_answers(response, key["packet-1"])
