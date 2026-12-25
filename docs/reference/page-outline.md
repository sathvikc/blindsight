# Measure a photographed page outline

Opt in to estimate four boundary corners of a single brighter, marked sheet against a contrasting surface. Sampled edge contrast supports the estimates.

```python
from blindsight import extract

d = extract("page.jpg", modules=["page_outline"])
page = d.get("page_outline").data
if page["status"] == "located":
    print(page["quad"])
```

```sh
blindsight page.jpg -m page_outline -f json
```

MCP: `describe_image` with `modules:["page_outline"]`. For `inspect_region`, coordinates are relative to the resulting crop.

## What the fields mean

- `status`: `located`, `not_found` or `ambiguous`. Only located results contain a quad. Multiple plausible surfaces abstain; an absence does not prove there is no sheet.
- `quad`: four estimated clockwise normalized pixel-center points, starting at the smallest x+y sum. Multiply x by original width minus one and y by height minus one. This is the analyzed raster orientation (stored JPEG/PNG or decoder-oriented TIFF), not an inferred text or reading orientation.
- `edge_support`: for each of the four cyclic edges, count of 48 local samples with a bright inward step of at least 12 luma units and median signed step. Each edge must have at least 35 of 48 supporting samples (at least 72%) and a median signed step of at least 18 luma units. The samples are spaced along the edge, not proof about every point. Small missing segments or corner cuts can still pass.
- `interior_evidence`: median luma, local dark-mark fraction and compact mark count. These measure appearance, not letters, language or paper material.
- `working_size` and `rectified_size_hint`: bounded detector raster and suggested rectification dimensions from the projected opposing sides. The hint is not the actual physical aspect ratio or a full-request memory limit.

A caller can produce a geometric preview explicitly with the existing OpenCV warp, without changing extraction:

```python
import cv2
import numpy as np
from PIL import Image
from blindsight import extract
from blindsight.context import check_image_size

path = "page.jpg"  # trusted local input
d = extract(path, modules=["page_outline"])
page = d.get("page_outline").data
if page["status"] == "located":
    with Image.open(path) as image:
        check_image_size(image)
        w, h = image.size
        q = np.float32(page["quad"]) * np.float32([w - 1, h - 1])
        u, v = page["rectified_size_hint"]
        scale = min(1, 1600 / max(u, v))
        u, v = max(2, round(u * scale)), max(2, round(v * scale))
        target = np.float32([[0, 0], [u-1, 0], [u-1, v-1], [0, v-1]])
        matrix = cv2.getPerspectiveTransform(q, target)
        preview = cv2.warpPerspective(np.asarray(image.convert("RGB")), matrix, (u, v))
        Image.fromarray(preview).save("preview.png")
```

Do not assume the geometric preview improves OCR or restores actual aspect ratio. Curved, dark, blank, low-contrast, cropped, obstructed or multiple surfaces may abstain or be missed; signs/screens and other visually equivalent marked planes may be accepted. No implicit inference of names, content, paper type or identity. [Frozen evidence and limitations](../../benchmark/page_geometry/README.md) includes actual labeled smartphone video frames and oblique photographs, synthetic corners and negative controls.
