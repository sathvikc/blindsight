"""Exact RGB bucket counts, ties and sample means in the color grid."""
from collections import Counter

import numpy as np
import pytest

from blindsight.modules.colors import _cell_dominant, _grid
from blindsight.colornames import to_hex


def oracle(cell):
    # Independent scalar bucket counts and original integer sample sums.
    pixels = [tuple(map(int, p)) for row in cell for p in row]
    bucket = lambda p: tuple(v // 32 for v in p)
    counts = Counter(map(bucket, pixels))
    winner = min(counts, key=lambda key: (-counts[key], key))
    selected = [p for p in pixels if bucket(p) == winner]
    return tuple(sum(p[i] for p in selected) // len(selected) for i in range(3))


@pytest.mark.parametrize("cell", [
    np.array([[[0, 31, 32], [31, 0, 63], [32, 0, 0], [63, 31, 31]]], dtype=np.uint8),
    np.array([[[31, 31, 31], [32, 32, 32]]], dtype=np.uint8),
    np.array([[[0, 255, 31], [31, 224, 0], [15, 240, 15]]], dtype=np.uint8),
    np.array([[[255, 255, 255]]], dtype=np.uint8),
    np.array([[[7, 9, 11]], [[8, 11, 13]]], dtype=np.uint8),
    np.array([[[255, 0, 0], [0, 255, 0], [0, 0, 255]]], dtype=np.uint8),
])
def test_exact_bucket_and_mean(cell):
    assert _cell_dominant(cell) == oracle(cell)


def test_all_512_buckets_tie_in_rgb_order():
    values = np.array([(r*32+31, g*32+31, b*32+31)
                       for r in range(8) for g in range(8) for b in range(8)],
                      dtype=np.uint8)
    # Reverse order to show lexicographic tie, not first observed sample.
    cell = values[::-1].reshape(16, 32, 3)
    assert _cell_dominant(cell) == oracle(cell) == (31, 31, 31)


def test_seeded_strided_cells_against_scalar_oracle():
    rng = np.random.default_rng(398214)
    for i in range(100):
        h, w = rng.integers(1, 36, 2)
        rgb = rng.integers(0, 256, size=(h, w*2, 3), dtype=np.uint8)
        cell = rgb[:, ::2]
        if i % 4 == 0:
            cell = cell[::-1, ::-1]
        if i % 5 == 0:
            cell[:1, :] = (31, 63, 95)
        assert _cell_dominant(cell) == oracle(cell)


def test_max_working_cell_exact_count_and_tie():
    # Largest cell in the 1600x1600 working grid is 534x534. Counts
    # stay far below float32's exact integer limit, even when all win.
    cell = np.full((534, 534, 3), 255, dtype=np.uint8)
    assert _cell_dominant(cell) == (255, 255, 255)
    cell[:, :267] = (0, 31, 32)
    cell[:267, :267] = (31, 0, 63)
    # Equal bucket totals, lower RGB bucket wins; floor exact sample means.
    assert _cell_dominant(cell) == (15, 15, 47)
    cell[-1, -1] = (31, 0, 63)
    assert _cell_dominant(cell) == (15, 15, 47)


def test_grid_max_working_image_and_odd_partitions():
    a = np.empty((1600, 1600, 3), dtype=np.uint8)
    for row in range(3):
        for col in range(3):
            a[row*1600//3:(row+1)*1600//3, col*1600//3:(col+1)*1600//3] = (
                31 + 64*row, 5 + 64*col, 255 - row - col)
    expected = [[to_hex((31 + 64*r, 5 + 64*c, 255-r-c)) for c in range(3)] for r in range(3)]
    assert [[x["hex"] for x in row] for row in _grid(a)] == expected
