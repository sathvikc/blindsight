"""Check valid 8-bit APNG samples against pixels specified before encoding."""
from __future__ import annotations

import io
import json
from pathlib import Path
import struct

import numpy as np
import pytest
from PIL import Image

from blindsight import extract, mcp_server
from blindsight.context import load_context


# Image mode, PNG color type, transparent key (if any), four input values, four
# expected displayed RGB colors after compositing onto white. Values adjacent to
# transparent keys stay opaque; half-transparent samples are not treated as keys.
CASES = [
    ("L", 0, 75, [75, 76, 0, 180], [(255,255,255), (76,76,76), (0,0,0), (180,180,180)]),
    ("RGB", 2, (10,20,30), [(10,20,30), (10,20,31), (12,50,200), (0,2,1)],
     [(255,255,255), (10,20,31), (12,50,200), (0,2,1)]),
    ("P", 3, bytes([0,128,255,255]), [0,1,2,3],
     [(255,255,255), (137,147,157), (70,80,90), (1,2,3)]),
    ("LA", 4, None, [(60,0),(60,128),(60,255),(200,255)],
     [(255,255,255), (157,157,157), (60,60,60), (200,200,200)]),
]


def encode(path, mode, key, samples, *, palette_bits=8):
    first, second = (Image.new(mode, (24, 16)) for _ in range(2))
    if mode == "P":
        palette = [240,0,240,20,40,60,70,80,90,1,2,3] + [0] * (768-12)
        first.putpalette(palette)
        second.putpalette(palette)
    first.paste(samples[3], (0,0,24,16))
    for i, value in enumerate(samples):
        second.paste(value, (6*i, 0, 6*(i+1), 16))
    options = {"transparency": key} if key is not None else {}
    if mode == "P":
        options["bits"] = palette_bits
    first.save(path, save_all=True, append_images=[second], duration=[100,250], loop=2,
               blend=[0,0], disposal=[0,0], **options)


def chunks(path):
    contents = path.read_bytes()
    pos = 8
    while pos < len(contents):
        length, kind = struct.unpack_from(">I4s", contents, pos)
        yield kind, contents[pos+8:pos+8+length]
        pos += 12 + length


def mcp(method, args):
    req = {"jsonrpc":"2.0", "id":1, "method":"tools/call", "params":{"name":method,"arguments":args}}
    output = io.StringIO()
    assert mcp_server.serve(io.StringIO(json.dumps(req)+"\n"), output) == 0
    return json.loads(output.getvalue())["result"]


@pytest.mark.parametrize("mode,color_type,key,samples,colors", CASES, ids=["gray-key", "rgb-key", "palette-alpha", "gray-alpha"])
def test_case_pixels_frame_and_local_crop(tmp_path, mode, color_type, key, samples, colors):
    src = tmp_path / "stripes.png"
    encode(src, mode, key, samples)
    parts = list(chunks(src))
    assert parts[0][0] == b"IHDR" and parts[0][1][8:10] == bytes([8,color_type])
    assert (b"tRNS" in dict(parts)) == (key is not None)
    expected = np.tile(np.repeat(np.array(colors, dtype=np.uint8), 6, axis=0)[None,:,:], (16,1,1))
    ctx = load_context(str(src), composite_alpha=True, frame_index=1)
    try:
        np.testing.assert_array_equal(ctx.rgb, expected)
    finally:
        ctx.pil.close()
    d = extract(str(src), modules=["stats"], frame_index=1).to_json()
    assert d["modules"]["stats"]["data"]["resolution"] == "24x16"
    assert d["source_frame"] == {
        "format": "APNG", "animation_status": "animated", "decoder_frame_index": 1,
        "animation_frame_index": 1, "frame_role": "animation-frame", "has_default_image": False,
        "decoder_frame_count": 2, "duration_ms": 250.0, "loop_field": 2, "loop_field_kind": "apng-num-plays",
    }
    crop = mcp("inspect_region", {"source": str(src), "x0":0.25, "x1":0.5, "y0":0, "y1":1,
                                  "frame_index":1,"modules":["stats"],"format":"json"})
    assert not crop["isError"]
    measured = json.loads(crop["content"][0]["text"])
    assert measured["region"]["box_pixels"] == [6,0,12,16]
    assert measured["source_frame"] == d["source_frame"]
    channels = measured["modules"]["stats"]["data"]["channels"]
    assert [channels[c]["mean"] for c in "rgb"] == list(colors[1])
    # No silent fallback to frame one when a caller asks beyond the timeline.
    with pytest.raises(ValueError):
        extract(str(src), modules=["stats"], frame_index=2)
    absent = mcp("describe_image", {"source":str(src),"frame_index":2,"modules":["stats"],"format":"json"})
    assert absent["isError"] and "structuredContent" not in absent

@pytest.mark.parametrize("bits", [2, 4])
def test_valid_lower_depth_palette_animation_is_refused_not_approximated(bits):
    # Use fixed inputs: Pillow 10.0 reads them but cannot encode them.
    src = Path(__file__).parent / "fixtures" / "apng-palettes" / f"palette-{bits}.png"
    assert dict(chunks(src))[b"IHDR"][8:10] == bytes([bits, 3])
    # The file is a real readable APNG, not a truncated or broken-file fixture.
    with Image.open(src) as animation:
        assert animation.n_frames == 2
        animation.seek(1)
        assert animation.convert("RGBA").getpixel((14, 8)) == (70, 80, 90, 255)
    with pytest.raises(ValueError, match="sample depth"):
        extract(str(src), modules=["stats"], frame_index=1)
    result = mcp("describe_image", {"source":str(src), "modules":["stats"], "frame_index":1, "format":"json"})
    assert result["isError"] and "sample depth" in result["content"][0]["text"]
    assert "structuredContent" not in result
