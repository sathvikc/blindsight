"""Fetch pinned source assets and their license documents; no runtime downloads."""
import concurrent.futures
import json
from pathlib import Path
import sys
from urllib.request import Request, urlopen

OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
SOURCES = json.loads(Path(__file__).with_name("sources.json").read_text())

def fetch(row, key):
    path = row[key]
    suffix = Path(path).suffix if key != "license_path" else ".txt"
    dest = OUT / (row["id"] + "-" + key + suffix)
    url = f"https://raw.githubusercontent.com/{row['repo']}/{row['commit']}/{path}"
    with urlopen(Request(url, headers={"User-Agent": "BlindSight local research"}), timeout=60) as response:
        data = response.read(2_000_001)
    if not data or len(data) > 2_000_000:
        raise ValueError(url)
    dest.write_bytes(data)
    print(dest.name, len(data), flush=True)

with concurrent.futures.ThreadPoolExecutor(max_workers=6) as executor:
    tasks = [executor.submit(fetch, row, k) for row in SOURCES
             for k in ("target", "distractor", "license_path")]
    for task in tasks:
        task.result()
