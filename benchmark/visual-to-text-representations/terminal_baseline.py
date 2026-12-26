"""Measure an optional, independently installed Chafa terminal renderer."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import re
import subprocess

from prepare import HERE, json_text
from generate import frozen_inputs
from represent import MAX_GRID_CELLS, grid_size


MODES = {
    "ascii_mosaic": ("--symbols", "ascii", "--colors", "none"),
    "braille_mosaic": ("--symbols", "braille", "--fill", "braille", "--colors", "none"),
    "ansi256_half_block": ("--symbols", "vhalf", "--fill", "vhalf", "--colors", "256"),
}
CSI = re.compile(rb"\x1b\[[0-?]*[ -/]*[@-~]")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chafa", default="chafa")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    version = subprocess.check_output([args.chafa, "--version"], text=True).splitlines()[0]
    env = {**os.environ, "TERM": "xterm-256color", "LC_ALL": "C.UTF-8"}
    base = [args.chafa, "-f", "symbols", "--stretch", "--exact-size", "off",
            "--font-ratio", "1/2", "--threads", "1", "--animate", "off",
            "--fg", "black", "--bg", "white"]
    measured, samples = {}, []
    for case, fixture in frozen_inputs().items():
        size = grid_size(tuple(fixture["size"]), MAX_GRID_CELLS, 2)
        measured[case] = {}
        for mode, arguments in MODES.items():
            raw = subprocess.check_output(
                [*base, "--size", f"{size[0]}x{size[1]}", *arguments, str(HERE / "inputs" / f"{case}.png")],
                env=env, timeout=10,
            )
            stripped = CSI.sub(b"", raw)
            lines = stripped.decode("utf-8").splitlines()
            if len(lines) != size[1] or any(len(row) != size[0] for row in lines):
                raise ValueError(f"unexpected {case} {mode} glyph dimensions")
            measured[case][mode] = {"utf8_bytes": len(raw), "control_bytes": len(raw) - len(stripped)}
            if case in ("r01", "r13") and mode != "ansi256_half_block":
                samples.append(f"{case} {mode}, {size[0]}x{size[1]}\n"
                               + "\n".join(f"|{line}|" for line in lines))
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "terminal-measurements.json").write_text(
        json_text({"version": version, "cases": measured}), encoding="ascii")
    (args.out / "terminal-examples.txt").write_text("\n\n".join(samples) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
