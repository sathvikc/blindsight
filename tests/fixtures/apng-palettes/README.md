# Palette animations

These two tiny synthetic files each have two frames and four palette colors. They differ only in palette index depth and encoding. Pillow 10.0 can read them but cannot write them using the later encoder interface, so the regression test uses these exact files on every host.

To recreate them with Pillow 13.0.0, run from the repository root:

```sh
python - <<'PY'
from pathlib import Path
import runpy
fixtures = runpy.run_path("tests/test_apng_sample_modes.py")
_, _, key, samples, _ = fixtures["CASES"][2]
out = Path("tests/fixtures/apng-palettes")
for bits in (2, 4):
    fixtures["encode"](out / f"palette-{bits}.png", "P", key, samples, palette_bits=bits)
PY
```

[Source hashes, the checked pixel and BlindSight's refusal on four decoder builds](../../../evidence/maintenance/0.32.9/decoder-compatibility/palette-results.json).
