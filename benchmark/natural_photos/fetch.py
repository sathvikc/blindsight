"""Fetch only manifest's individually public-domain source renditions; never upload."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen
from PIL import Image

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    sources = json.loads(Path(__file__).with_name("sources.json").read_text())
    args.folder.mkdir(parents=True, exist_ok=True)
    def get(row):
        target = args.folder / (row["id"] + ".jpg")
        if not target.exists():
            with urlopen(row["url"], timeout=45) as response:
                target.write_bytes(response.read())
        with Image.open(target) as image:
            # Dimensions only; never examine location/identity metadata.
            image.verify()
        digest = hashlib.sha256(target.read_bytes()).hexdigest()
        if "sha256" in row and digest != row["sha256"]:
            raise ValueError(f"{row['id']}: source changed")
        return row["id"], digest
    for key, sha in ThreadPoolExecutor(max_workers=6).map(get, sources):
        print(key, sha)
if __name__ == "__main__":
    main()
