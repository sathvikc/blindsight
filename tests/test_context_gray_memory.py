"""Exact existing grayscale rounding and bounded working-raster row blocks."""
import numpy as np
import pytest
from PIL import Image

from blindsight import context


def prior_luma(rgb):
    # This is the exact preceding public context operation, not an integer
    # approximation (which differs at some RGB integer-luma boundaries).
    return np.dot(rgb[..., :3], [0.299, 0.587, 0.114]).astype(np.uint8)


@pytest.mark.parametrize("shape, expected_rows", [
    ((1, 1), [1]),
    ((1, 1600), [1]),
    ((1600, 1), [1600]),
    ((256, 1024), [256]),  # exact target boundary
    ((257, 1024), [256, 1]),
    ((501, 777), [337, 164]),
    ((1600, 1599), [163] * 9 + [133]),
])
def test_luma_blocks_preserve_bytes_and_partition_rows(monkeypatch, shape, expected_rows):
    rng = np.random.default_rng(719103)
    rgb = rng.integers(0, 256, size=(*shape, 3), dtype=np.uint8)
    expected = prior_luma(rgb)
    dot = np.dot
    observed = []

    def trace(a, b):
        observed.append(a.shape[0])
        return dot(a, b)

    monkeypatch.setattr(context.np, "dot", trace)
    result = context._luma8(rgb)
    assert observed == expected_rows
    assert result.dtype == np.uint8 and result.flags.c_contiguous
    np.testing.assert_array_equal(result, expected)


@pytest.mark.parametrize("stride", [1, -1])
def test_grayscale_noncontiguous_and_integer_boundary_samples(stride):
    # These samples expose rounding changes from direct float/integer
    # arithmetic on the reference host; compare the preceding dot itself
    # so agreement does not assume a platform's floating implementation.
    colors = np.array([[0, 72, 24], [0, 78, 151], [255, 255, 255],
                       [1, 1, 1], [255, 0, 0], [3, 66, 214],
                       [0, 0, 0], [255, 255, 0]], dtype=np.uint8)
    a = np.resize(colors, (700, 800, 3))
    rgb = a[::stride, ::2*stride]
    assert not rgb.flags.c_contiguous
    assert rgb.shape[0] * rgb.shape[1] > context._GRAY_BATCH_PIXELS
    np.testing.assert_array_equal(context._luma8(rgb), prior_luma(rgb))


def test_actual_resized_context_gray_uses_same_working_raster(tmp_path):
    a = np.empty((1601, 1600, 3), dtype=np.uint8)
    a[:, :800] = (0, 72, 24)
    a[:, 800:] = (0, 78, 151)
    path = tmp_path / "large.png"
    Image.fromarray(a).save(path)
    ctx = context.load_context(str(path), composite_alpha=True)
    assert (ctx.width, ctx.height) == (1600, 1601)
    assert ctx.rgb.shape == (1600, 1599, 3)
    np.testing.assert_array_equal(ctx.gray, prior_luma(ctx.rgb))
    assert ctx.gray.dtype == np.uint8
