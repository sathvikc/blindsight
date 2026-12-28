"""Compare installed packages by input. Reads local files only; downloads nothing."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw
import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
for name in ("base", "full", "fixtures", "frozen", "out"):
    parser.add_argument("--" + name, required=True, type=Path)
a = parser.parse_args()
sources = {r["file"]: r for r in json.loads(a.frozen.read_text())}
imgdir = a.fixtures
known = ["spreadsheet", "merge", "split", "truth", "cssgrid"]
for stem in known:
    path = imgdir / (stem + ".png")
    assert hashlib.sha256(path.read_bytes()).hexdigest() == sources[path.name]["sha256"]
grids = ["intact", "merged-control", "horizontal", "blank"]


def synth(path, name):
    im = Image.new("RGB", (240, 160), "white")
    d = ImageDraw.Draw(im)
    if name != "blank":
        for y in (20, 50, 80, 110, 140):
            d.line((20, y, 220, y), fill="black")
        if name != "horizontal":
            for x in (20, 70, 120, 170, 220):
                d.line(
                    (x, 50 if name == "merged-control" and x == 70 else 20, x, 140),
                    fill="black",
                )
    im.save(path)


def baseline(path):
    arr = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE) < 200
    h, w = arr.shape

    def positions(values):
        hits = np.flatnonzero(values >= 0.5)
        return [
            int((g[0] + g[-1]) // 2)
            for g in np.split(hits, np.flatnonzero(np.diff(hits) > 1) + 1)
            if len(g)
        ]

    ys, xs = positions(arr.mean(axis=1)), positions(arr.mean(axis=0))
    if min(len(ys), len(xs)) < 3 or min(np.diff(ys)) < 10 or min(np.diff(xs)) < 10:
        return []
    if sum(
        arr[max(0, y - 1) : y + 2, max(0, x - 1) : x + 2].any() for y in ys for x in xs
    ) < 0.75 * len(ys) * len(xs):
        return []
    return [
        {
            "rows": len(ys) - 1,
            "cols": len(xs) - 1,
            "bbox": [xs[0], ys[0], xs[-1], ys[-1]],
        }
    ]


def score(stem, rows):
    if stem == "spreadsheet":
        return None
    if stem in ("truth", "cssgrid", "horizontal", "blank"):
        return {"no_ruled_table": not rows}
    case = (
        (3, 4, [16, 16, 418, 193])
        if stem in ("merge", "split")
        else (4, 4, [20, 20, 220, 140])
    )
    if len(rows) != 1:
        return {"one_table": False}
    item = rows[0]
    r, c, box = case
    p = item["bbox"]
    area = lambda b: max(0, b[2] - b[0]) * max(0, b[3] - b[1])
    inter = area(
        [max(p[0], box[0]), max(p[1], box[1]), min(p[2], box[2]), min(p[3], box[3])]
    )
    iou = inter / (area(p) + area(box) - inter)
    return {
        "counts_match": (r, c) == (item["rows"], item["cols"]),
        "outer_bbox_iou": round(iou, 4),
        "outer_bbox_iou_at_least_0.9": bool(iou >= 0.9),
    }


def mcp_requests(path, name):
    return (
        "\n".join(
            json.dumps(q)
            for q in [
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {
                        "protocolVersion": "2025-06-18",
                        "clientInfo": {"name": "table-check", "version": "1"},
                        "capabilities": {},
                    },
                },
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {
                    "jsonrpc": "2.0",
                    "id": 2,
                    "method": "tools/call",
                    "params": {
                        "name": "describe_image",
                        "arguments": {
                            "source": str(path),
                            "modules": [name],
                            "format": "json",
                        },
                    },
                },
            ]
        )
        + "\n"
    )


def run(py, mode, path, module, plugins, tmp):
    trace = tmp / f"{py.parent.parent.name}-{mode}-{path.stem}-{module}-{plugins}.json"
    proc = subprocess.run(
        [
            str(py),
            "-I",
            str(HERE / "probe.py"),
            mode,
            str(path),
            module,
            str(trace),
            plugins,
        ],
        cwd=tmp,
        input=mcp_requests(path, module) if mode == "mcp" else None,
        text=True,
        capture_output=True,
        timeout=90,
        env={
            **os.environ,
            "OPENBLAS_NUM_THREADS": "1",
            "OMP_NUM_THREADS": "1",
            "OMP_THREAD_LIMIT": "1",
        },
        check=True,
    )
    if mode == "mcp":
        reps = [json.loads(x) for x in proc.stdout.splitlines()]
        assert [r["id"] for r in reps] == [1, 2] and not reps[-1]["result"]["isError"]
        payload = reps[-1]["result"]["structuredContent"]
    else:
        payload = json.loads(proc.stdout)
    return payload, json.loads(trace.read_text())


def main(tmp):
    paths = {n: imgdir / (n + ".png") for n in known}
    for n in grids:
        paths[n] = tmp / (n + ".png")
        synth(paths[n], n)

    def compare(arg):
        stem, path = arg
        with Image.open(path) as im:
            w, h = im.size
        row = {
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "size": [w, h],
            "baseline": baseline(path),
            "installations": {},
        }
        row["baseline_score"] = score(stem, row["baseline"])
        compare_geo = []
        for env, py in (("base", a.base), ("ocr", a.full)):
            descs = []
            traces = {}
            for mode in ("python", "cli", "mcp"):
                result, trace = run(py, mode, path, "tables", "no", tmp)
                descs.append(result)
                traces[mode] = trace
            assert descs[0] == descs[1] == descs[2]
            raw = descs[0]["modules"]["tables"]["data"]["tables"]
            geo = [{k: t[k] for k in ("rows", "cols", "bbox", "position")} for t in raw]
            compare_geo.append(geo)
            px = [
                {
                    "rows": t["rows"],
                    "cols": t["cols"],
                    "bbox": [
                        round(v * dim, 3) for v, dim in zip(t["bbox"], (w, h, w, h))
                    ],
                }
                for t in geo
            ]
            row["installations"][env] = {
                "geometry": geo,
                "geometry_score": score(stem, px),
                "cells_present": [t["cells"] is not None for t in raw],
                "api_cli_mcp_agree": True,
                "probes": traces,
            }
        row["same_geometry_across_installations"] = compare_geo[0] == compare_geo[1]
        return stem, row

    # Isolated subprocesses; no shared package state, no performance claims.
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows = dict(pool.map(compare, paths.items()))
    # These exercise actual discovery and the installed Haar classifier. There
    # is no third-party plugin installed and no expectation of a detected face.
    ctrl = {}
    for mode in ("python", "cli", "mcp"):
        desc, trace = run(a.full, mode, paths["intact"], "faces", "yes", tmp)
        ctrl[mode] = trace
        assert (
            trace["counts"].get("cv2.CascadeClassifier", 0) > 0
            and trace["counts"].get("blindsight.plugins.discover", 0) > 0
        )
    res = {"cases": rows, "controls": {"faces_and_plugin_discovery": ctrl}}
    a.out.write_text(json.dumps(res, indent=2, sort_keys=True) + "\n")


with tempfile.TemporaryDirectory() as t:
    main(Path(t))
