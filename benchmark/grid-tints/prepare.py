"""Freeze controlled edits and paired originals outside the source tree."""
from __future__ import annotations

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def original(row, root):
    name = row["id"]
    if row["url"].startswith("https://"):
        path = root / "raw" / name
        if not path.exists():
            subprocess.run(["curl", "-fsSL", "--max-time", "120", "--max-filesize",
                            "70000000", "-o", path, row["url"]], check=True)
    else:
        path = HERE.parents[1] / row["url"]
    if digest(path) != row["sha256"]:
        raise ValueError(f"Source drift: {name}")
    if row["url"].endswith(".pdf"):
        page = "7" if name == "cotton" else "1"
        path = BytesIO(subprocess.check_output([
            "pdftoppm", "-f", page, "-l", page, "-singlefile", "-scale-to", "800",
            "-png", path]))
    elif row["url"].endswith(".svg"):
        import cairosvg
        path = BytesIO(cairosvg.svg2png(bytestring=path.read_bytes(), output_width=800))
    with Image.open(path) as src:
        rgba = src.convert("RGBA")
        im = Image.new("RGB", src.size, "white")
        im.paste(rgba, mask=rgba.getchannel("A"))
        im.thumbnail((800, 800), Image.Resampling.LANCZOS)
        return np.array(im)


def save(path, a):
    Image.fromarray(a.astype(np.uint8)).save(path, **(
        dict(quality=78, subsampling=2) if path.suffix == ".jpg" else {}))
    return path


def read(path):
    with Image.open(path) as im:
        return np.array(im.convert("RGB"), np.int16)


def generate(root):
    (root / "raw").mkdir(parents=True, exist_ok=True)
    cases = root / "cases"
    cases.mkdir(exist_ok=True)
    rows = json.loads((HERE / "sources.json").read_text())
    refs = {r["id"]: save(cases / (r["id"] + ".png"), original(r, root)) for r in rows}
    if len(set(map(digest, refs.values()))) != len(rows):
        raise ValueError("duplicate source")
    pairs = []

    def record(split, group, kind, q, r, boxes):
        diff = read(q) - read(r)
        truth = [dict(box=box, mean=np.round(diff[y:v, x:u].mean((0, 1)), 5).tolist())
                 for box in boxes for x, y, u, v in [box]]
        pairs.append(dict(id=q.stem, query=q.name, reference=r.name, split=split,
                          group=group, kind=kind, shape=list(diff.shape[:2]),
                          query_sha256=digest(q), reference_sha256=digest(r), truth=truth))

    for index, row in enumerate(rows):
        if row["group"] == "challenge":
            continue
        name = row["id"]
        r = refs[name]
        a = read(r)
        h, w = a.shape[:2]
        rng = np.random.default_rng(243000 + index)
        bw, bh = max(54, w // 6), max(48, h // 6)

        def box(x, y):
            return [x, y, x + bw, y + bh]

        def emit(tag, b, boxes=(), jpeg=False, kind=None):
            q = save(cases / (name + "-" + tag + (".jpg" if jpeg else ".png")), b.clip(0, 255))
            record(row["split"], row["group"], kind or ("positive" if boxes else "negative"),
                   q, r, boxes)

        x = int(rng.integers(0, w - 2 * bw))
        y = int(rng.integers(0, h - bh))
        mid = box(x, y)
        edge = box(w - bw, 0)
        far = box(w - bw - 9, h - bh - 11)
        near = box(11, 13)
        other = box(x + bw, y)
        noise = rng.integers(-6, 7, a.shape, dtype=np.int16)
        for tag, regions, jpeg, noisy in [
            ("plain", [(mid, [-8, 6, -4])], False, False),
            ("edge", [(edge, [-6, -7, -7])], False, False),
            ("noisy", [(mid, [5, -9, -2])], False, True),
            ("jpeg", [(mid, [-12, 7, -8])], True, False),
            ("two", [(near, [-9, -4, 6]), (far, [4, -8, -12])], True, False),
            ("touch", [(mid, [-13, -3, 4]), (other, [8, 2, -12])], False, True),
        ]:
            b = a + noise if noisy else a.copy()
            for (l, t, u, v), delta in regions:
                b[t:v, l:u] += delta
            emit(tag, b, [p[0] for p in regions], jpeg)
        emit("copy", a)
        emit("reexport", a, jpeg=True)
        emit("grain", a + noise)
        emit("drift", a + [-2, 3, -3])
        # Sparse high-contrast line work and a point overlay can move a box
        # mean significantly without a distributed mild shift of its pixels.
        b = a.copy()
        patch = b[y:y+bh, x:x+bw:7]
        patch[:] = np.where(patch > 127, patch - 90, patch + 90)
        emit("hatch", b)
        b = a.copy()
        patch = b[y:y+bh, x:x+bw]
        mask = rng.random((bh, bw)) < .12
        patch[mask] = np.where(patch[mask] > 127, patch[mask] - 80, patch[mask] + 80)
        emit("points", b)
        emit("misaligned", np.roll(a, 1, axis=1), kind="challenge")

    for split, seed in [("dev", 124), ("holdout", 837)]:
        rng = np.random.default_rng(seed)
        a = np.full((441, 593, 3), seed % 128 + 64, dtype=np.int16)
        if split == "holdout":
            a += (np.indices(a.shape[:2]).sum(0) % 2 * 40)[..., None].astype(np.int16)
        r = save(cases / f"control-{seed}.png", a)
        for tag in ("tint", "specks", "dither", "same"):
            b = a.copy()
            boxes = []
            if tag == "tint":
                b[69:143, 13:109] += [-6, 8, 5]
                boxes = [[13, 69, 109, 143]]
            if tag == "specks":
                b[rng.random(a.shape[:2]) < .005] += 50
            if tag == "dither":
                b[::2] += 10
                b[1::2] -= 10
            q = save(cases / f"control-{seed}-{tag}.png", b)
            record(split, "synthetic", "positive" if boxes else "negative", q, r, boxes)
    for earlier, later in [("florida-aug", "florida-sep"), ("fw4--2024", "fw4--2025")]:
        record("holdout", "published", "challenge", refs[later], refs[earlier], [])
    return pairs


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    manifest = json.dumps(generate(args.root), separators=(",", ":")) + "\n"
    target = HERE / "manifest.json"
    if target.exists() and target.read_text() != manifest:
        raise SystemExit("manifest mismatch")
    if not target.exists():
        target.write_text(manifest)
    print(sha256(manifest.encode()).hexdigest())
