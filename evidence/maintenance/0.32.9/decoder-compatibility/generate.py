"""Write 32 valid TIFFs and two frozen APNGs to a scratch directory."""
import json
from pathlib import Path
import shutil
import sys
import zlib

import numpy as np
from PIL import Image


def arrays():
    gray = (np.arange(11 * 16, dtype=np.uint16).reshape(11, 16) * 341).astype("<u2")
    rgb = np.stack((gray % 177, gray % 239, gray % 251), axis=-1).astype("uint8")
    return {"gray16": gray, "rgb8": rgb}


def oriented(a, code):
    return {
        1: lambda: a, 2: lambda: a[:, ::-1], 3: lambda: a[::-1, ::-1],
        4: lambda: a[::-1], 5: lambda: a.swapaxes(0, 1), 6: lambda: np.rot90(a, 3),
        7: lambda: a.swapaxes(0, 1)[::-1, ::-1], 8: lambda: np.rot90(a, 1),
    }[code]()


def generate(out):
    out.mkdir(parents=True, exist_ok=True)
    manifest = []
    for mode, pixels in arrays().items():
        for compression in ("raw", "tiff_adobe_deflate"):
            for code in range(1, 9):
                path = out / f"{mode}-{compression}-{code}.tif"
                with Image.fromarray(pixels) as image:
                    image.save(path, compression=compression, tiffinfo={274: code})
                with Image.open(path) as source, path.open("rb") as stream:
                    tags = source.tag_v2
                    assert tags[274] == code
                    strips = []
                    for offset, length in zip(tags[273], tags[279]):
                        stream.seek(offset)
                        data = stream.read(length)
                        strips.append(data if compression == "raw" else zlib.decompress(data))
                # Inspect actual stored strip bytes, not the writer's display.
                assert b"".join(strips) == pixels.tobytes()
                manifest.append((path.name, mode, compression, code))
    repo = Path(__file__).resolve().parents[4]
    for path in (repo / "tests/fixtures/apng-palettes").glob("*.png"):
        shutil.copyfile(path, out / path.name)
    (out / "files.json").write_text(json.dumps(manifest))


if __name__ == "__main__":
    generate(Path(sys.argv[1]))
