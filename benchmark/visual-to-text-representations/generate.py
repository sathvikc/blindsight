"""Render the frozen rasters and build the private key and blind packets."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from itertools import cycle
from pathlib import Path
from random import Random
from statistics import median
from time import perf_counter_ns

import cv2
import numpy as np
import PIL
from PIL import Image

from prepare import HERE, digest, json_text, read_json
from represent import MAX_PAYLOAD_BYTES, ascii_art, edge_art, palette_grid, structured_json


ARMS = ("ascii", "edge", "palette", "json", "json_palette")
LETTERS = "ABCD"
SEED = 833027
PACKETS = 4
INSTRUCTIONS = """Use only the evidence in each item. Grids are read top to bottom, left to right.
In grayscale ASCII, the vertical bars delimit each row. Spaces inside the bars are image cells.
For each item choose one letter.
Return one JSON object mapping each item number (as a string) to A, B, C or D."""
JSON_HEADER = "Measured image JSON (regions are color, x0,y0,x1,y1,area in percent)."


def render_case(path: Path, spec: dict) -> tuple[dict, dict, dict]:
    raw = path.read_bytes()
    if digest(raw) != spec["png_sha256"]:
        raise ValueError(f"{path.name}: PNG SHA-256 mismatch")
    started = perf_counter_ns()
    with Image.open(path) as opened:
        if opened.mode != "RGB" or opened.info or list(opened.size) != spec["size"]:
            raise ValueError(f"{path.name}: invalid canonical raster")
        image = opened.copy()
    loaded = perf_counter_ns()
    if digest(image.tobytes()) != spec["rgb_sha256"]:
        raise ValueError(f"{path.name}: RGB SHA-256 mismatch")

    started_ascii = perf_counter_ns()
    ascii_result, luma_mae = ascii_art(image)
    started_edge = perf_counter_ns()
    edge_result, edge_metrics = edge_art(image)
    started_palette = perf_counter_ns()
    palette_result, rgb_mae = palette_grid(image)
    started_json = perf_counter_ns()
    json_payload, native_size = structured_json(str(path))
    finished = perf_counter_ns()
    json_block = f"{JSON_HEADER}\n{json_payload}"
    palette_block = palette_result.text()
    framed_ascii = "\n".join((ascii_result.header, *(f"|{row}|" for row in ascii_result.rows)))
    payloads = {"ascii": framed_ascii, "edge": edge_result.text(), "palette": palette_block,
                "json": json_block, "json_palette": f"{json_block}\n{palette_block}"}
    bytes_by_arm = {arm: len(payload.encode("utf-8")) for arm, payload in payloads.items()}
    if max(bytes_by_arm.values()) > MAX_PAYLOAD_BYTES:
        raise ValueError(f"{path.name}: excessive per-item payload")
    return payloads, {
        "bytes": bytes_by_arm,
        "native_json_bytes_without_source": native_size,
        "ascii_luma_mae_vs_area_samples": round(luma_mae, 3),
        "palette_rgb_mae_vs_area_samples": round(rgb_mae, 3),
        "palette_round_trip_matches_quantized_rgb": True,
        **edge_metrics,
    }, {
        "load_rgb": loaded - started,
        "ascii": started_edge - started_ascii,
        "edge": started_palette - started_edge,
        "palette": started_json - started_palette,
        "json_including_builtin_decode": finished - started_json,
    }


def plan(labels: dict) -> tuple[list[list[dict]], dict]:
    rng = Random(SEED)
    strata = defaultdict(list)
    for case, label in labels.items():
        stratum = label["stratum"]
        strata["human" if stratum.startswith("human_") else stratum].append(case)
    controls = strata.pop("control")
    for cases in strata.values():
        rng.shuffle(cases)
    phases = list(range(len(ARMS)))
    rng.shuffle(phases)
    phase_by_case = dict(zip((case for cases in strata.values() for case in cases), cycle(phases)))

    positions = list(range(len(labels)))
    rng.shuffle(positions)
    correct_start = dict(zip(labels, (position % len(LETTERS) for position in positions)))
    packets, answer_key = [], {}
    for packet in range(PACKETS):
        order = list(labels)
        rng.shuffle(order)
        items, key = [], {}
        for position, case in enumerate(order, 1):
            item_id = str(position)
            label = labels[case]
            arm = (ARMS[(phase_by_case[case] + packet) % len(ARMS)] if case not in controls
                   else ARMS[(controls.index(case) + packet) % len(ARMS)])
            others = list(label["distractors"])
            rng.shuffle(others)
            correct = (correct_start[case] + packet) % len(LETTERS)
            others.insert(correct, label["answer"])
            items.append({"item": item_id, "case": case, "arm": arm,
                          "question": label["question"], "choices": others})
            key[item_id] = {"case": case, "arm": arm, "correct": LETTERS[correct],
                            "stratum": label["stratum"]}
        packets.append(items)
        answer_key[f"packet-{packet + 1}"] = key
    return packets, answer_key


def packet_text(items: list[dict], payloads: dict) -> str:
    blocks = [INSTRUCTIONS]
    for item in items:
        choices = "\n".join(f"{letter}. {choice}" for letter, choice in zip(LETTERS, item["choices"]))
        evidence = payloads[item["case"]][item["arm"]]
        blocks.append(f"Item {item['item']}\n{item['question']}\n{choices}\n---\n{evidence}\n---")
    return "\n\n".join(blocks) + "\n"


def frozen_inputs() -> dict:
    saved = read_json(HERE / "frozen.json")
    for name in ("labels", "sources"):
        if digest((HERE / f"{name}.json").read_bytes()) != saved[f"{name}_sha256"]:
            raise ValueError(f"{name} changed after fixture freeze")
    return saved["inputs"]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--inputs", type=Path, default=HERE / "inputs")
    parser.add_argument("--timings", type=Path, help="optional separate machine-local report")
    args = parser.parse_args()
    frozen = frozen_inputs()
    cv2.setNumThreads(1)
    cv2.setRNGSeed(0)
    cv2.ocl.setUseOpenCL(False)

    payloads, measurements, timing = {}, {}, defaultdict(list)
    for case, spec in frozen.items():
        path = args.inputs / f"{case}.png"
        rendered, metrics, elapsed = render_case(path, spec)
        payloads[case] = rendered
        measurements[case] = metrics
        for step, nanos in elapsed.items():
            timing[step].append(nanos)

    labels = read_json(HERE / "labels.json")
    if labels.keys() != frozen.keys():
        raise ValueError("frozen input/label cases differ")
    packets, key = plan(labels)
    destination = args.out / "packets"
    destination.mkdir(parents=True, exist_ok=True)
    packet_stats = {}
    for index, items in enumerate(packets, 1):
        packet = f"packet-{index}"
        data = packet_text(items, payloads)
        (destination / f"{packet}.txt").write_text(data, encoding="ascii")
        packet_stats[packet] = {
            "bytes": len(data.encode("ascii")),
            "lines": len(data.splitlines()),
            "core_arm_counts": dict(Counter(v["arm"] for v in key[packet].values()
                                            if v["stratum"] != "control")),
        }
    (args.out / "answer-key.json").write_text(json_text(key), encoding="ascii")
    (args.out / "measurements.json").write_text(
        json_text({"packets": packet_stats, "cases": measurements}), encoding="ascii")
    illustrations = ["Example grids from the frozen pilot. Keep these out of blind sessions."]
    for case in ("r01", "r06", "r13"):
        for arm in ("ascii", "edge", "palette"):
            illustrations.append(f"{case}, {arm}\n---\n{payloads[case][arm]}\n---")
    (args.out / "examples.txt").write_text("\n\n".join(illustrations) + "\n", encoding="ascii")

    if args.timings:
        args.timings.write_text(json_text({
            "Pillow": PIL.__version__, "OpenCV": cv2.__version__, "NumPy": np.__version__,
            "rasters_per_step": len(frozen),
            "median_ms": {step: round(median(samples) / 1e6, 4) for step, samples in timing.items()},
        }), encoding="ascii")


if __name__ == "__main__":
    main()
