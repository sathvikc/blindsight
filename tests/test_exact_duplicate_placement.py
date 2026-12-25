from __future__ import annotations

import cv2
import numpy as np
import pytest
from PIL import Image, ImageDraw

from blindsight import compare_images, locate_image
from blindsight.image_changes import render_changes
from blindsight.image_relation import _exact_translation_duplicates, render_location


def _brute(query, reference):
    h, w = query.shape[:2]
    return [[x, y, x+w, y+h]
            for y in range(reference.shape[0]-h+1)
            for x in range(reference.shape[1]-w+1)
            if np.array_equal(query, reference[y:y+h, x:x+w])]


def test_exact_native_witness_matches_small_bruteforce_oracle():
    rng = np.random.default_rng(377)
    for i in range(240):
        h, w = map(int, rng.integers(1, 8, 2))
        rh, rw = map(int, rng.integers([h, w], [h+8, w+8]))
        # A small palette exercises repeated/overlapping and byte-alignment cases.
        q = rng.integers(0, 4, (h, w, 3), dtype=np.uint8)
        r = rng.integers(0, 4, (rh, rw, 3), dtype=np.uint8)
        for _ in range(i % 4):
            y = int(rng.integers(rh-h+1)); x = int(rng.integers(rw-w+1))
            r[y:y+h, x:x+w] = q
        expected = _brute(q, r)
        result = _exact_translation_duplicates(q, r)
        assert (result["status"] == "two_exact") == (len(expected) >= 2)
        assert len({tuple(b) for b in result["boxes"]}) == len(result["boxes"])
        assert all(box in expected for box in result["boxes"])
        assert result["status"] != "cap"


def test_exact_overlapping_matches_and_nonidentical_color():
    q = np.tile(np.array([[[3, 26, 240], [17, 120, 19]]], np.uint8), (5, 3, 1))
    r = np.tile(q[:, :2], (1, 6, 1))
    assert _exact_translation_duplicates(q, r)["boxes"] == [[0,0,6,5],[2,0,8,5]]
    r = np.full((7, 14, 3), 245, np.uint8)
    r[:5,:6] = q; r[2:7,8:14] = q
    r[4,10,1] ^= 1
    assert _exact_translation_duplicates(q, r)["status"] == "not_found"


def test_bounded_exact_check_cap_is_not_a_duplicate():
    q = np.tile(np.array([[[5,10,15],[210,220,230]]], np.uint8), (64,64,1))
    q[-1,0] = [75,90,120]
    r = np.tile(np.array([[[5,10,15],[210,220,230]]], np.uint8), (1200,600,1))
    result = _exact_translation_duplicates(q, r)
    assert result["status"] == "cap"
    assert result["boxes"] == []
    assert result["full_checks"] == 128
    assert result["checked_pixels"] <= 16_000_000


@pytest.mark.parametrize("seed", [441, 875])
def test_known_native_ui_duplicates_refuse_shared_public_paths(tmp_path, seed):
    rng = np.random.default_rng(seed)
    im = Image.new("RGB", (360,240), "#e9eef6")
    draw = ImageDraw.Draw(im)
    draw.rectangle((0,0,359,45), fill="#15233a")
    draw.text((15,10), "Panel "+str(seed), fill="white")
    for i in range(8):
        y=55+i*21
        draw.text((14,y), f"{rng.integers(10000,99999)} item {i}", fill="#223344")
        draw.rectangle((185,y,185+int(rng.integers(14,130)),y+10),fill="#3696d0")
    q = np.asarray(im)
    r = np.full((720,1080,3),245,np.uint8)
    r[40:280,32:392]=q; r[430:670,675:1035]=q
    qp=tmp_path/"query.png"; rp=tmp_path/"reference.png"
    im.save(qp); Image.fromarray(r).save(rp)
    location=locate_image(qp,rp); comparison=compare_images(qp,rp)
    assert location["status"] == comparison["status"] == "abstain"
    expected=[[32,40,392,280],[675,430,1035,670]]
    # Other supported OpenCV versions may already refuse at earlier checks.
    for result in (location, comparison["location"]):
        assert "reference_quad" not in result
        if result["reason"] == "exact_duplicate_placement":
            assert result["exact_duplicate_boxes"] == expected
    if location["reason"] == "exact_duplicate_placement":
        assert "Exact native reference RGB boxes" in render_location(location)
    if comparison["location"]["reason"] == "exact_duplicate_placement":
        assert "Exact native reference RGB boxes" in render_changes(comparison)


def test_row_proposal_cap_and_full_pixel_budget():
    r = np.tile(np.array([[[5,10,15],[210,220,230]]], np.uint8), (1200,600,1))
    q = r[:64,:128].copy()
    # The second selected row contains a color missing in reference.
    q[32,0] = [75,90,120]
    result = _exact_translation_duplicates(q, r)
    assert result["status"] == "cap"
    assert result["row_matches"] == 8192
    assert result["full_checks"] == 0
    assert result["boxes"] == []
    q = r[:400,:400].copy()
    q[-1,0] = [75,90,120]
    result = _exact_translation_duplicates(q, r)
    assert result["status"] == "cap"
    assert result["checked_pixels"] == 16_000_000
    assert result["full_checks"] == 100
    assert result["boxes"] == []


def test_resampled_reference_does_not_check_exact_native_equality(tmp_path, monkeypatch):
    import blindsight.image_relation as relation
    rng = np.random.default_rng(337)
    ref = cv2.resize(rng.integers(20,230,(225,375,3),np.uint8), (1500,900), interpolation=cv2.INTER_CUBIC)
    q = ref[200:660,450:1020]
    qp=tmp_path/"query.png"; rp=tmp_path/"reference.png"
    Image.fromarray(q).save(qp); Image.fromarray(ref).save(rp)
    def fail(*args):
        pytest.fail("resampled RGB must not be used as native exact evidence")
    monkeypatch.setattr(relation, "_exact_translation_duplicates", fail)
    result=locate_image(qp,rp)
    assert result["reference_working_size"] != result["reference_size"]
    assert result["status"] == "mapped"
