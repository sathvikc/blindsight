"""Serialize a real Path descriptor; count a selected-page path lookup."""
import json
from pathlib import Path
from os import PathLike

from PIL import Image
from blindsight import extract, __version__

print(f"Blindsight {__version__}")
print('extract(Path("sample.png"))')
descriptor = extract(Path("sample.png"), modules=["stats"])
try:
    encoded = json.dumps(descriptor.to_json())
except TypeError as error:
    print(f"{type(error).__name__}: {error}")
else:
    print(json.dumps({"source": json.loads(encoded)["source"]}))
    print("JSON serialization: OK")
    Path("descriptor.json").write_text(encoded + "\n")


class CountedPath(PathLike):
    calls = 0

    def __fspath__(self):
        self.calls += 1
        return "pages.tif"


# A tiny authored two-page TIFF. Each call returns the same lexical path.
first = Image.new("L", (16, 12), 30)
first.save("pages.tif", save_all=True,
           append_images=[Image.new("L", (20, 16), 90)])
path = CountedPath()
print("extract(path, page_index=1)")
page = extract(path, modules=["stats"], page_index=1)
print(f"Selected page: {page.source_page['ifd_index']}")
print(f"Path lookups: {path.calls}")
