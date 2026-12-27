"""Caller-owned, optional decoder recipe; this is not a BlindSight runtime API."""
from __future__ import annotations

import argparse
from pathlib import Path
import json

from PIL import Image
import pillow_heif

MAX_BYTES = 64 * 1024 * 1024
MAX_PIXELS = 32_000_000


def convert(source: Path, destination: Path, *, allow_collection: bool = False) -> dict:
    """Decode only the selected primary and save an explicitly lossy-depth proxy.

    No metadata, color profile, depth or auxiliary items are copied. Pixel
    geometry refers only to the decoder's transformed raster, not stored
    container coordinates. Use only trusted local files; not a security sandbox.
    """
    if not source.is_file() or source.stat().st_size > MAX_BYTES:
        raise ValueError("expected a local regular input no larger than 64 MiB")
    pillow_heif.register_heif_opener(
        thumbnails=False, depth_images=False, aux_images=False, decode_threads=1
    )
    with Image.open(source) as image:
        if image.format != "HEIF":
            raise ValueError("decoder did not identify HEIF")
        count = image.n_frames
        index = image.tell()
        mime = getattr(image, "custom_mimetype", None)
        if (type(count) is not int or type(index) is not int or not 0 <= index < count
                or image.info.get("primary") is not True):
            raise ValueError("decoder did not establish a selected primary")
        if not allow_collection and (count != 1 or not isinstance(mime, str)
                                     or "sequence" in mime.lower()):
            raise ValueError("collection/sequence or unknown MIME; explicitly choose primary-only conversion")
        before = image.size
        if before[0] * before[1] > MAX_PIXELS:
            raise ValueError("primary exceeds the 32 megapixel recipe bound")
        image.load()
        if (image.width * image.height > MAX_PIXELS or image.mode not in ("RGB", "RGBA")
                or image.tell() != index or image.info.get("primary") is not True):
            raise ValueError("decoded primary exceeds bound or is not a supported 8-bit RGB(A) raster")
        # Fresh image: avoid attaching a source profile, EXIF, XMP or thumbnail.
        proxy = Image.frombytes(image.mode, image.size, image.tobytes())
        scope = {
            "decoder_selected_primary_index": index,
            "decoder_reported_top_level_count": count,
            "decoder_mime": mime,
            "source_bit_depth_reported": image.info.get("bit_depth"),
            "source_icc_present": bool(image.info.get("icc_profile")),
            "decoded_size": list(image.size),
            "decoded_mode": image.mode,
            "metadata_copied": False,
        }
    created = False
    try:
        with destination.open("xb") as out:
            created = True
            proxy.save(out, format="PNG")
    except Exception:
        if created:
            destination.unlink(missing_ok=True)
        raise
    return scope


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--allow-collection-primary-only", action="store_true")
    args = parser.parse_args()
    print(json.dumps(convert(args.source, args.destination,
                             allow_collection=args.allow_collection_primary_only), indent=2))
