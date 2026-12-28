"""Use ImageMagick to check the orientation oracle at the original sample depth."""
import json
from pathlib import Path
import subprocess
import sys

from generate import arrays, oriented


def check(path):
    inputs = json.loads((path / "files.json").read_text())
    for name, mode, _, code in inputs:
        depth, output = ("16", "gray:-") if mode == "gray16" else ("8", "rgb:-")
        raw = subprocess.check_output(
            ["magick", str(path / name), "-auto-orient", "-endian", "LSB",
             "-depth", depth, output], timeout=15,
        )
        assert raw == oriented(arrays()[mode], code).tobytes(), name
    print(f"{len(inputs)} ImageMagick outputs match the literal oriented sample arrays")


if __name__ == "__main__":
    check(Path(sys.argv[1]))
