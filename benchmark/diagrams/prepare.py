"""Explicit benchmark setup only. Fetch pinned Commons inputs, render locally.

See PROTOCOL.md for authors, sources and licenses. No downloads at runtime.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen


def prepare(root: Path):
    root.mkdir(exist_ok=True)
    cases = json.loads(Path(__file__).with_name("cases.json").read_text())
    for name, case in cases.items():
        if case["group"] != "public":
            continue
        source = root / (name + ".svg")
        if not source.exists():
            # Commons stores files under the first one and two MD5 hex digits
            # of the filename. Verify file contents separately with SHA-256.
            prefix = hashlib.md5(
                source.name.encode(), usedforsecurity=False
            ).hexdigest()
            url = "https://upload.wikimedia.org/wikipedia/commons/"
            url += f"{prefix[0]}/{prefix[:2]}/{quote(source.name)}"
            request = Request(
                url,
                headers={
                    "User-Agent": "BlindsightDiagramBenchmark/0.8 (https://github.com/sathvikc/blindsight)"
                },
            )
            with urlopen(request, timeout=45) as response:
                content = response.read(1_000_000)
        else:
            content = source.read_bytes()
        if hashlib.sha256(content).hexdigest() != case["svg"]:
            raise ValueError(f"Source changed: {source.name}")
        if not source.exists():
            source.write_bytes(content)
        subprocess.run(
            [
                "inkscape",
                str(source),
                "-w",
                "960",
                "-b",
                "white",
                "-y",
                "1",
                "-o",
                str(source.with_suffix(".png")),
            ],
            check=True,
        )


if __name__ == "__main__":
    prepare(Path(sys.argv[1]).resolve())
