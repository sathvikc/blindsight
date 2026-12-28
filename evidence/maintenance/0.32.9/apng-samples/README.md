# Does transparency survive APNG frame selection?

![Expected stripes on the left; pixels read by BlindSight on the right](frames.png)

Each row is the second frame in a generated 24 × 16 animation. The white
stripe was transparent in the input. In the top two rows, a sample only one
unit away from the transparency key must stay opaque. In the bottom two, the
half-transparent stripe must blend with white rather than disappear.

**Result:** All 1,536 displayed pixels matched the colors specified before
encoding. FFmpeg decoded the four animations independently and agreed on every
pixel after the same white matte. The installed 0.32.9 CLI returned the expected
channel means (rounded to one decimal); the installed MCP command returned the
exact color of each of the 16 stripe regions.

Two other fixtures were valid 2- and 4-bit palette animations. Pillow could
read them, but BlindSight does not support frame selection at those depths.
The Python API and MCP both refused them rather than returning approximate
pixels. These six tests add no format support: they cover one selected frame
and one blend/disposal combination, not all APNGs.

## Reproduce it

Run these commands from the repo root with the test dependencies installed.
The second command needs FFmpeg, the DejaVu Sans font and a separate install of
the 0.32.9 wheel; pass that install's command paths. Output goes to a scratch
directory, not the repo.

```sh
python -m pytest -q tests/test_apng_sample_modes.py
python evidence/maintenance/0.32.9/apng-samples/replay.py \
  /path/to/wheel-env/bin/blindsight /path/to/wheel-env/bin/blindsight-mcp /tmp/apng-proof
```

[Measurements for each file](results.json) · [Replay script](replay.py).
Reference: Python 3.12.16, Pillow 13.0.0, FFmpeg 7.1.6 on Linux. The full
suite passed 1,794 tests with no skips. In the APNG module the untested
statements fell from 33 to 27 and untested branch exits from 33 to 27. Across
the package, coverage is 5,309/5,742 statements and 2,074/2,420 branch exits,
with zero excluded lines. No shipped code or package version changed.
