"""Build or verify the pilot's metadata-free, canonical RGB stills."""

from __future__ import annotations

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from random import Random

from PIL import Image, ImageDraw, ImageOps


HERE = Path(__file__).resolve().parent
MAX_SIDE = 320


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def json_text(value) -> str:
    return json.dumps(value, ensure_ascii=True, indent=2) + "\n"


def digest(data: bytes) -> str:
    return sha256(data).hexdigest()


def canonical(source: Image.Image, crop: list[int] | None = None, *,
              mpo_frame: int | None = None) -> Image.Image:
    if source.format == "MPO" and mpo_frame == 0:
        source.seek(0)  # This source is an MPO containing two JPEG renditions.
    elif (source.format not in ("JPEG", "PNG", None)
          or getattr(source, "n_frames", 1) != 1 or mpo_frame is not None):
        raise ValueError("unsupported pilot raster or frame")
    oriented = ImageOps.exif_transpose(source)
    rgba = oriented.convert("RGBA")
    visual = Image.alpha_composite(Image.new("RGBA", rgba.size, "white"), rgba).convert("RGB")
    if crop is not None:
        x0, y0, x1, y1 = crop
        if not (0 <= x0 < x1 <= visual.width and 0 <= y0 < y1 <= visual.height):
            raise ValueError("crop outside display raster")
        visual = visual.crop(crop)
    visual.thumbnail((MAX_SIDE, MAX_SIDE), Image.Resampling.LANCZOS)
    return Image.frombytes("RGB", visual.size, visual.tobytes())


def synthetic(kind: str) -> Image.Image:
    if kind == "permuted_tiles":
        raster = Image.new("RGB", (16, 16))
        pixels = ["white"] * 128 + ["black"] * 128
        Random(6691).shuffle(pixels)
        draw = ImageDraw.Draw(raster)
        for offset, color in enumerate(pixels):
            draw.point((offset % 16, offset // 16), fill=color)
        return raster.resize((192, 192), Image.Resampling.NEAREST)

    raster = Image.new("RGB", (192, 192), "white")
    if kind == "blank":
        return raster
    draw = ImageDraw.Draw(raster)
    draw.ellipse((18, 18, 173, 173), fill="#f4c348", outline="#242127", width=5)
    for x in (66, 126):
        draw.ellipse((x - 7, 66, x + 7, 80), fill="#242127")
    if kind == "mouth_upturned":
        draw.arc((52, 86, 140, 141), 12, 168, fill="#242127", width=7)
    elif kind == "mouth_oval":
        draw.ellipse((78, 99, 114, 141), fill="#242127")
    else:
        raise ValueError(f"unknown synthetic control {kind}")
    return raster


def build(originals: Path, output: Path) -> dict:
    records = {}
    output.mkdir(parents=True, exist_ok=True)
    for record in read_json(HERE / "sources.json"):
        case = record["id"]
        if "synthetic" in record:
            visual = synthetic(record["synthetic"])
        else:
            raw = (originals / f"{case}.src").read_bytes()
            if digest(raw) != record["source_sha256"]:
                raise ValueError(f"{case}: original SHA-256 mismatch")
            with Image.open(BytesIO(raw)) as source:
                if list(source.size) != record["encoded_size"]:
                    raise ValueError(f"{case}: original size mismatch")
                visual = canonical(source, record.get("display_crop_xyxy"),
                                   mpo_frame=record.get("mpo_frame"))
        encoded = BytesIO()
        visual.save(encoded, format="PNG", compress_level=6)
        data = encoded.getvalue()
        (output / f"{case}.png").write_bytes(data)
        records[case] = {"png_sha256": digest(data), "rgb_sha256": digest(visual.tobytes()),
                         "size": list(visual.size)}
    return records


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("originals", type=Path, help="verified downloads named <id>.src")
    parser.add_argument("output", type=Path)
    parser.add_argument("--freeze", action="store_true", help="create a new freeze record once")
    args = parser.parse_args()
    frozen = HERE / "frozen.json"
    if args.freeze and frozen.exists():
        parser.error("frozen.json already exists")
    labels_hash = digest((HERE / "labels.json").read_bytes())
    manifest_hash = digest((HERE / "sources.json").read_bytes())
    records = {"labels_sha256": labels_hash, "sources_sha256": manifest_hash,
               "inputs": build(args.originals, args.output)}
    if args.freeze:
        frozen.write_text(json_text(records), encoding="utf-8")
    elif records != read_json(frozen):
        raise SystemExit("prepared input or manifest diverged from the freeze record")
    print(f"Verified {len(records['inputs'])} sources: {digest(frozen.read_bytes())}")


if __name__ == "__main__":
    main()
