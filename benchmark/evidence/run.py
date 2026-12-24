"""Local synthetic evidence audit; use the same Python environment for both checkouts.

Run from candidate root: python benchmark/evidence/run.py BASELINE_CHECKOUT
Only generated images are used. No network or external inference.
"""
from __future__ import annotations

import csv
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]


def cli(checkout, path, *opts):
    return subprocess.check_output(
        [sys.executable, "-m", "blindsight.cli", str(path), *opts],
        cwd=checkout, text=True, timeout=60).removesuffix("\n")


def section(text, module):
    title = {"ocr": "OCR", "exif": "EXIF"}.get(module, module.title())
    marker = f"[{title}]\n"
    return text.split(marker, 1)[1].split("\n\n", 1)[0] if marker in text else ""


def run(baseline):
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(("fixture", "sha256", "ground_truth", "module", "budget", "full_chars", "compact_chars",
                     "full_exact", "compact_exact", "module_omitted", "full_unchanged"))
    with tempfile.TemporaryDirectory() as temp:
        temp = Path(temp)
        palette = Image.new("P", (101, 79))
        palette.putpalette([255, 0, 0, 0, 0, 255] + [0] * 762)
        ImageDraw.Draw(palette).rectangle((53, 12, 90, 45), fill=1)
        transparent = Image.new("RGBA", (101, 79), (255, 0, 0, 0))
        ImageDraw.Draw(transparent).rectangle((53, 12, 90, 45), fill=(0, 0, 255, 255))
        orientation = Image.Exif()
        orientation[274] = 6
        orientation[271] = "Synthetic camera"
        fixtures = [
            ("palette.png", palette, {}, "colors", "#FF0000"),
            ("transparent.png", transparent, {}, "stats", "101x79"),
            ("thin.png", Image.new("RGB", (3200, 1), (0, 255, 0)), {}, "stats", "3200x1"),
            ("solid.png", Image.new("RGB", (127, 89), (0, 0, 255)), {}, "colors", "#0000FF"),
            ("exif.jpg", Image.new("RGB", (101, 79), "blue"), {"exif": orientation}, "exif", "Synthetic camera"),
        ]
        cases = []
        for name, image, options, module, fact in fixtures:
            path = temp / name
            image.save(path, **options)
            cases.append((path, module, fact))
        for name, module, fact in [
            ("qr_code.png", "codes", "https://sathvikc.github.io/lume-js/"),
            ("receipt.png", "ocr", "687.75"),
            ("price_table.png", "tables", "$29.99"),
            ("bar_chart.png", "ocr", "Quarterly Revenue"),
            ("app_ui.png", "ocr", "Notifications"),
        ]:
            cases.append((ROOT / "examples/images" / name, module, fact))
        for path, module, fact in cases:
            old = cli(baseline, path)
            full = cli(ROOT, path)
            for budget in (1200, 600):
                compact = cli(ROOT, path, "--max-chars", str(budget))
                omitted = any(module + " (" in line for line in compact.splitlines()
                              if line.startswith("omitted complete sections"))
                # Count exact literals only inside their responsible section.
                writer.writerow((path.name, hashlib.sha256(path.read_bytes()).hexdigest(),
                                 fact, module, budget, len(full), len(compact),
                                 fact in section(full, module), fact in section(compact, module),
                                 omitted, old == full))
                assert old == full, path.name
                assert len(compact) <= budget
                if omitted:
                    assert not section(compact, module)



if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve())
