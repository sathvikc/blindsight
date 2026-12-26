"""Resolve every pinned repository README target, including packaged metadata."""
from __future__ import annotations

import argparse
from email import message_from_bytes
from pathlib import Path
import re
import subprocess
from urllib.parse import unquote, urlsplit
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]


def targets(text):
    links = re.findall(r"!?\[[^\]]*\]\(([^)]+)\)", text)
    assert all(link.startswith(("https://", "http://", "#", "mailto:")) for link in links)
    pins = set()
    for link in links:
        u = urlsplit(link)
        parts = u.path.split("/")
        if u.netloc == "github.com" and parts[1:4] == ["sathvikc", "blindsight", "blob"]:
            ref, path = parts[4], "/".join(parts[5:])
        elif u.netloc == "raw.githubusercontent.com" and parts[1:3] == ["sathvikc", "blindsight"]:
            ref, path = parts[3], "/".join(parts[4:])
        else:
            continue
        assert re.fullmatch(r"[a-f0-9]{40}", ref) and path, link
        pins.add((ref, unquote(path)))
    return links, pins


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--wheel", type=Path, required=True)
    args = p.parse_args()
    readme = (ROOT/"README.md").read_text()
    with ZipFile(args.wheel) as z:
        meta = message_from_bytes(z.read(next(n for n in z.namelist() if n.endswith("/METADATA"))))
    packaged = meta.get_payload()
    links, pins = targets(readme)
    packaged_links, packaged_pins = targets(packaged)
    assert links == packaged_links and pins == packaged_pins
    for ref, path in sorted(pins):
        subprocess.run(["git", "cat-file", "-e", ref+"^{commit}"], cwd=ROOT, check=True)
        subprocess.run(["git", "cat-file", "-e", ref+":"+path], cwd=ROOT, check=True)
    print(f"Resolved {len(pins)} pinned repository commit/path targets in both README and {meta['Version']} wheel METADATA ({len(links)} links).")


if __name__ == "__main__":
    main()
