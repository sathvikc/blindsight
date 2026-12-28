"""Real decoder capability: test the missing-feature side rather than skipping it."""
from pathlib import Path

import numpy as np
from PIL import Image, features
import pytest

from blindsight import extract
from blindsight.context import load_context
from blindsight.mcp_server import _extract_from_source


@pytest.mark.parametrize("tagged", [False, True])
@pytest.mark.parametrize("color_mode", ["decoded", "icc-srgb"])
def test_png_profile_choice_on_this_host(tmp_path, tagged, color_mode):
    x, y = np.meshgrid(np.arange(24), np.arange(16))
    truth = np.stack([x*10, y*16, (x*23+y*9) % 256], axis=-1).astype(np.uint8)
    path = Path(__file__).parent / "fixtures/icc/tagged-rgb.png"
    if not tagged:
        path = tmp_path / "untagged.png"
        Image.fromarray(truth).save(path)

    error = None
    if color_mode == "icc-srgb":
        if not tagged:
            error = "icc-srgb requires an embedded ICC profile"
        elif not features.check("littlecms2"):
            error = "icc-srgb requires Pillow ImageCms with LittleCMS"
    options = dict(modules=["stats"], color_mode=color_mode)
    crop = dict(crop=(.25, 0, .75, .5), **options)
    if error:
        with pytest.raises(ValueError, match=f"^{error}$"):
            extract(str(path), **options)
        with pytest.raises(ValueError, match=f"^{error}$"):
            _extract_from_source(str(path), **crop)
        return

    ctx = load_context(str(path), composite_alpha=True, color_mode=color_mode)
    try:
        np.testing.assert_array_equal(ctx.rgb, truth)
    finally:
        ctx.pil.close()
    desc = extract(str(path), **options)
    assert (desc.color_view is not None) == (color_mode == "icc-srgb")
    region = _extract_from_source(str(path), **crop).to_json()
    assert region["region"]["box_pixels"] == [6, 0, 18, 8]
    measured = region["modules"]["stats"]["data"]["channels"]
    np.testing.assert_allclose([measured[c]["mean"] for c in "rgb"],
                               truth[:8, 6:18].mean(axis=(0, 1)), atol=.051)
