"""Score a pinned third-party product-photo dataset without copying its photos.

The source labels are filenames, not new human annotations. Run freeze before
testing; thereafter do not change the manifest in response to decoder output.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import subprocess
import sys
import time
from pathlib import Path

PIN = "20116d3295d4f8a13b50c5271222a8c24c718d41"
BASE = "b1d77c8895b145d71b052fdd1d9476ca1639ae5b"
CURRENT = "e67e432fd54b69eda3867bde75f59a61ff73a08b"
SUBDIR = "zxing-zbar/existing_dataset"
# The contact sheet reveals two bottles with labels, contrary to the dataset's
# one-code-per-image description. Exclude before testing, not for a bad score.
MULTI_PHOTO = "4250665325581_3.jpg"


def git_ref(path):
    return subprocess.check_output(["git", "-C", str(path), "rev-parse", "HEAD"],
                                   text=True).strip()


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def expected(filename):
    value = re.fullmatch(r"(\d+)_(\d+)\.jpg", filename).group(1)
    valid = sum(int(d) * (1 if i % 2 == 0 else 3)
                for i, d in enumerate(value[::-1])) % 10 == 0
    if filename == MULTI_PHOTO:
        return value, "excluded_multiple_visible_labels", ""
    # A zero-padded UPC-A can look like a 13-digit EAN in a filename; a
    # shorter code is also ambiguous. Score their literal values separately.
    if len(value) != 13 or value.startswith("0") or not valid:
        return value, "value_only", ""
    return value, "primary", "EAN-13"


def manifest(dataset):
    if git_ref(dataset) != PIN:
        raise ValueError("Wrong dataset commit")
    rows = []
    for path in sorted((dataset / SUBDIR).glob("*.jpg")):
        value, group, kind = expected(path.name)
        rows.append(dict(file=path.name, sha256=sha(path), expected_value=value,
                         group=group, expected_type=kind))
    if len(rows) != 170 or len({r["sha256"] for r in rows}) != 170:
        raise ValueError("Dataset count/hash mismatch")
    return rows


def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def read_csv(path):
    with path.open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def token(value, expected_value):
    """Retain expected public product labels only; hash any other payload."""
    if value == expected_value:
        return value
    return "sha256:" + hashlib.sha256(value.encode("utf-8")).hexdigest()


def measure(args, rows):
    import cv2
    from PIL import Image
    cv2.setNumThreads(1)
    mode = args.mode
    if mode == "zbar":
        from pyzbar.pyzbar import decode
    else:
        checkout = args.checkout.resolve()
        required = BASE if mode == "main" else CURRENT
        if git_ref(checkout) != required:
            raise ValueError(f"Wrong Blindsight revision for {mode}")
        if subprocess.run(["git", "-C", str(checkout), "diff", "--quiet", "HEAD", "--"],
                          check=False).returncode:
            raise ValueError("Tracked Blindsight files are not clean")
        sys.path.insert(0, str(checkout))
        import blindsight
        assert Path(blindsight.__file__).resolve().is_relative_to(checkout)
        options = {"codes_backend": "zxing"} if mode == "zxing" else {}

    def trial(path):
        start = time.perf_counter_ns()
        if mode == "zbar":
            with Image.open(path) as img:
                values = decode(img.convert("L"))
            codes = [{"type": {"EAN13": "EAN-13", "EAN8": "EAN-8",
                               "UPCA": "UPC-A", "CODE128": "Code 128"}.get(s.type, s.type),
                      "value": s.data.decode("utf-8", errors="replace")} for s in values]
            status = {}
        else:
            desc = blindsight.extract(str(path), modules=["codes"], **options)
            desc.to_text()
            entry = desc.to_json()["modules"]["codes"]
            status = entry["data"].get("status", {}) if entry["available"] else {"module": "unavailable"}
            codes = entry["data"].get("codes", []) if entry["available"] else []
        elapsed_ms = (time.perf_counter_ns() - start) / 1e6
        # Do not visit a barcode URL or publish unexpected contents.
        pairs = sorted((c["type"], c["value"]) for c in codes)
        return pairs, status, elapsed_ms

    results = []
    count = 1 if mode == "zbar" else 3
    included = [row for row in rows if row["group"] != "excluded_multiple_visible_labels"]
    trial(args.dataset / SUBDIR / included[0]["file"])  # warmup
    for row in included:
        trials = [trial(args.dataset / SUBDIR / row["file"]) for _ in range(count)]
        expected_value = row["expected_value"]
        expected_type = row["expected_type"]
        pairs, status, _ = trials[0]
        literal = sum(value == expected_value for _, value in pairs)
        correct = sum((kind, value) == (expected_type, expected_value) for kind, value in pairs)
        typed = sum(kind == expected_type for kind, _ in pairs) if expected_type else ""
        result = dict(file=row["file"], returned=len(pairs), literal=literal,
                      typed=typed, joint=correct if expected_type else "",
                      status=json.dumps(status, sort_keys=True, separators=(",", ":")),
                      labels=json.dumps([[kind, token(value, expected_value)] for kind, value in pairs],
                                        separators=(",", ":")),
                      stable=all((p, s) == (pairs, status) for p, s, _ in trials),
                      times_ms=";".join(f"{ms:.3f}" for _, _, ms in trials))
        results.append(result)
    write_csv(args.output, results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path, help="pinned Dynamsoft dataset checkout")
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--mode", choices=["freeze", "main", "opencv", "zxing", "zbar"], required=True)
    parser.add_argument("--checkout", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    args.dataset = args.dataset.resolve()
    rows = manifest(args.dataset)
    if args.mode == "freeze":
        if args.manifest.exists():
            raise ValueError("Refuse to overwrite a frozen manifest")
        write_csv(args.manifest, rows)
    else:
        if read_csv(args.manifest) != rows:
            raise ValueError("Dataset changed from frozen manifest")
        if not args.output or (args.mode != "zbar" and not args.checkout):
            parser.error("measurement requires --output and (except zbar) --checkout")
        measure(args, rows)


if __name__ == "__main__":
    main()
