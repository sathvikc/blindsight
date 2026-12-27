"""Frame scope for licensed, file-backed AVIF samples."""

from __future__ import annotations

import base64
import json
from pathlib import Path
import subprocess
import sys

import pytest
from PIL import Image, UnidentifiedImageError, features

from blindsight import compare_images, extract, find_occurrences, locate_image
from blindsight.context import load_context


pytestmark = pytest.mark.skipif("avif" not in features.get_supported(), reason="Pillow AVIF decoder unavailable")
_FIXTURES = Path(__file__).parent / "fixtures" / "avif"
_SEQUENCE = _FIXTURES / "colors-animated-8bpc.avif"
_ALPHA = _FIXTURES / "colors-animated-8bpc-alpha-exif-xmp.avif"
_HIGH_DEPTH = _FIXTURES / "colors-animated-12bpc-keyframes-0-2-3.avif"
_STILL = _FIXTURES / "white_1x1.avif"
_NOTICE = "source frame: AVIF decoder index 0 (animation frame 0)"


@pytest.mark.parametrize(("source", "delay"), [(_SEQUENCE, 33), (_ALPHA, 167), (_HIGH_DEPTH, 1000)])
def test_animated_avif_reports_only_decoder_frame_zero(source, delay):
    desc = extract(str(source), modules=["stats"])
    assert desc.to_json()["source_frame"] == {
        "format": "AVIF",
        "animation_status": "animated",
        "decoder_frame_index": 0,
        "animation_frame_index": 0,
        "frame_role": "animation-frame",
        "has_default_image": False,
        "decoder_frame_count": 5,
        "duration_ms": delay,
        "loop_field": None,
        "loop_field_kind": "unavailable",
    }
    assert _NOTICE in desc.to_text()
    assert "only this decoded frame was analyzed" in desc.to_text()


def test_decoder_pixels_and_still_scope():
    still = extract(str(_STILL), modules=["stats"])
    assert "source_frame" not in still.to_json()
    assert "source frame:" not in still.to_text()
    black = load_context(str(_SEQUENCE), composite_alpha=True)
    assert black.visual_pil.getextrema() == ((0, 0), (0, 0), (0, 0))
    alpha = load_context(str(_ALPHA), composite_alpha=True)
    assert alpha.pil.getchannel("A").getextrema() == (128, 128)
    assert alpha.visual_pil.getextrema() == ((127, 127), (127, 127), (127, 127))
    high_depth = load_context(str(_HIGH_DEPTH), composite_alpha=True)
    assert high_depth.pil.mode == "RGBA"
    assert high_depth.rgb.dtype.name == "uint8"


def test_avif_refusals(tmp_path):
    with pytest.raises(ValueError, match="outside the available sequence"):
        extract(str(_STILL), modules=["stats"], frame_index=1)
    with pytest.raises(ValueError, match="outside the available sequence"):
        extract(str(_SEQUENCE), modules=["stats"], frame_index=5)
    with pytest.raises(ValueError, match="display coordinates support still JPEG"):
        extract(str(_STILL), modules=["stats"], coordinate_frame="display")
    with pytest.raises(ValueError, match="JPEG.*PNG"):
        extract(str(_STILL), modules=["stats"], color_mode="icc-srgb")
    truncated = tmp_path / "truncated.avif"
    truncated.write_bytes(_SEQUENCE.read_bytes()[:64])
    with pytest.raises(UnidentifiedImageError):
        extract(str(truncated), modules=["stats"])


def test_pairwise_frame_scope_and_still_only_refusals(tmp_path):
    still = tmp_path / "black.png"
    Image.new("RGB", (150, 150)).save(still)
    scope = extract(str(_SEQUENCE), modules=["stats"]).to_json()["source_frame"]
    assert locate_image(_SEQUENCE, still)["query_source_frame"] == scope
    assert compare_images(still, _SEQUENCE)["location"]["reference_source_frame"] == scope
    assert find_occurrences(_SEQUENCE, still)["reason"] == "animated_image"


def test_avif_cli_and_mcp_inline_crop():
    desc = extract(str(_ALPHA), modules=["stats"]).to_json()
    cli = subprocess.run(
        [sys.executable, "-m", "blindsight", str(_ALPHA), "-m", "stats", "-f", "json"],
        capture_output=True, text=True, check=True,
    )
    assert json.loads(cli.stdout) == desc
    inline = "data:image/avif;base64," + base64.b64encode(_ALPHA.read_bytes()).decode("ascii")
    messages = [
        {
            "jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                       "clientInfo": {"name": "avif-scope-test", "version": "1"}},
        },
        {
            "jsonrpc": "2.0", "id": 2, "method": "tools/call",
            "params": {"name": "inspect_region", "arguments": {
                "source": inline, "x0": 0, "y0": 0, "x1": 0.5, "y1": 0.5,
                "modules": ["stats"], "format": "json",
            }},
        },
    ]
    mcp = subprocess.run(
        [sys.executable, "-m", "blindsight.mcp_server"], capture_output=True, text=True, check=True,
        input="".join(json.dumps(message) + "\n" for message in messages),
    )
    result = json.loads(mcp.stdout.splitlines()[-1])["result"]
    assert not result["isError"]
    crop = result["structuredContent"]
    assert json.loads(result["content"][0]["text"]) == crop
    assert crop["source_frame"] == desc["source_frame"]
    assert crop["region"]["box_pixels"] == [0, 0, 75, 75]
    assert crop["image_view"]["alpha_partial_pixels"] == 75 * 75
    assert crop["modules"]["stats"]["data"]["channels"] == desc["modules"]["stats"]["data"]["channels"]
