"""Alternating paired benchmark for one exact-output color-stage change."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
from profile import clock, diff


def old_grayscale(rgb):
    # Exact 0.7.1 expression. ImageContext guarantees uint8 RGB.
    spread = rgb.max(axis=2).astype("int16") - rgb.min(axis=2).astype("int16")
    return float(spread.mean()) < 10.0


def main():
    import numpy as np
    from blindsight import extract
    from blindsight.modules import colors
    p = argparse.ArgumentParser()
    p.add_argument("--manifest", type=Path, required=True)
    p.add_argument("--runs", type=int, default=8)
    args = p.parse_args()
    candidate = colors._is_grayscale
    rows = []
    for item in json.loads(args.manifest.read_text()):
        if item["category"] != "fresh synthetic":
            continue
        path = item["path"]
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == item["sha256"]
        # First color extraction primes imports + filesystem; not scored.
        for modules in (["colors"], ["stats", "colors", "regions", "structure", "shapes"]):
            extract(path, modules=modules)
            for n in range(args.runs):
                pair = []
                for label, fn in ((("old", old_grayscale), ("new", candidate)) if n % 2 == 0
                                  else (("new", candidate), ("old", old_grayscale))):
                    elapsed = []
                    def timed(rgb):
                        start = clock()
                        value = fn(rgb)
                        elapsed.append(diff(start))
                        return value
                    colors._is_grayscale = timed
                    start = clock()
                    desc = extract(path, modules=modules)
                    total = diff(start)
                    desc.source = item["id"]
                    raw = json.dumps(desc.to_json(), sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=False).encode()
                    body = desc.to_text().encode()
                    assert len(elapsed) == 1, desc.to_json()
                    pair.append({"label": label, "total": total, "grayscale": elapsed[0],
                                 "json_sha256": hashlib.sha256(raw).hexdigest(),
                                 "text_sha256": hashlib.sha256(body).hexdigest()})
                assert pair[0]["json_sha256"] == pair[1]["json_sha256"]
                assert pair[0]["text_sha256"] == pair[1]["text_sha256"]
                rows.append({"id": item["id"], "mode": "colors" if len(modules)==1 else "visual",
                             "pair": n, "runs": pair})
            colors._is_grayscale = candidate
    # Exhaust all 2^24 RGB combinations in 256 chunks; check spread equality
    # (not just the aggregate grayscale boolean).
    gg, bb = np.meshgrid(np.arange(256, dtype=np.uint8),
                         np.arange(256, dtype=np.uint8), indexing="ij")
    for red in range(256):
        rgb = np.stack([np.full_like(gg, red), gg, bb], axis=-1)
        prior = rgb.max(axis=2).astype(np.int16) - rgb.min(axis=2).astype(np.int16)
        r, g, b = np.moveaxis(rgb, -1, 0)
        direct = np.maximum(np.maximum(r, g), b) - np.minimum(np.minimum(r, g), b)
        np.testing.assert_array_equal(prior, direct)
        assert old_grayscale(rgb) == candidate(rgb)
    print(json.dumps({"rows": rows, "all_rgb_triplets_checked": 256**3}, indent=2))


if __name__ == "__main__":
    main()
