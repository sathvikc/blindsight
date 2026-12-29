"""Replay the four visible, empty NIST radio outlines (evaluation only)."""
import argparse
import hashlib
import json
import math
import subprocess
from pathlib import Path

import fitz
from PIL import Image


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def iou(a, b):
    overlap = max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(
        0, min(a[3], b[3]) - max(a[1], b[1])
    )
    area = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1])
    return overlap / (area - overlap)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("pdf", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--cli", default="blindsight")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    expected = json.loads(Path(__file__).with_name("receipt.json").read_text())
    assert sha(args.pdf) == expected["source_sha256"], "Different source revision"

    document = fitz.open(args.pdf)
    page = document[125]  # A-32, Figure 5A-2
    clip = fitz.Rect(163, 555, 449, 635)
    for scale in (1, 1.25, 1.5, 2, 3):
        page.get_pixmap(
            matrix=fitz.Matrix(scale, scale), clip=clip, alpha=False
        ).save(args.out / f"nist-scale-{scale}.png")

    native = document.extract_image(759)
    assert native["ext"] == "png"
    import io
    with Image.open(io.BytesIO(native["image"])) as raster:
        assert raster.size == (1109, 926)
        raster.crop((0, 370, 1109, 688)).save(args.out / "nist-native-crop.png")

    # Work in the output directory so source labels are identical.
    for case in expected["cases"]:
        name = case["image"]
        assert sha(args.out / name) == case["sha256"], name
        output = subprocess.check_output(
            [args.cli, name, "-m", "control_marks", "-f", "json"],
            cwd=args.out,
            text=True,
        )
        actual = json.loads(output)
        assert actual == case["result"], name
        width, height = actual["width"], actual["height"]
        if name == "nist-native-crop.png":
            reference = [(x, y - 370, r, b - 370)
                         for x, y, r, b in expected["ground_truth_native_boxes"]]
        else:
            scale = float(name.removeprefix("nist-scale-").removesuffix(".png"))
            x, y, r, b = expected["pdf_image_rect"]
            dx = math.floor(expected["pdf_clip"][0] * scale)
            dy = math.floor(expected["pdf_clip"][1] * scale)
            reference = [
                ((x + x0 * (r - x) / 1109) * scale - dx,
                 (y + y0 * (b - y) / 926) * scale - dy,
                 (x + x1 * (r - x) / 1109) * scale - dx,
                 (y + y1 * (b - y) / 926) * scale - dy)
                for x0, y0, x1, y1 in expected["ground_truth_native_boxes"]
            ]
        matches = []
        for mark in actual["modules"]["control_marks"]["data"]["controls"]:
            x, y, w, h = mark["box"]
            box = (x * width, y * height, (x + w) * width, (y + h) * height)
            overlap = [iou(box, ref) for ref in reference]
            best = max(overlap)
            assert best >= .5, (name, box)
            matches.append((overlap.index(best), best))
        assert len({i for i, _ in matches}) == len(matches), name
        print(name, "exact", "minimum IoU", round(min(v for _, v in matches), 3))


if __name__ == "__main__":
    main()
