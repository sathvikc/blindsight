# Share only the evidence your model needs

Blindsight runs locally, but its output is not automatically private or anonymized. Decide what a model needs to see **before** sending it a descriptor, raw image or tool argument.

## What can be included

- The default descriptor includes EXIF. Its fields can reveal the capture date, device make/model (free-form source strings), GPS presence and display orientation. The EXIF module does not emit GPS coordinates, serial numbers or arbitrary comments as separate fields. Select modules explicitly to exclude the EXIF section.
- A descriptor's `source` label can contain the local path, filename or full requested URL, including a query string. An explicit module selection does not remove it. Orientation, measured dimensions, selected frame/page and crop bounds may still be present because they document the coordinate frame.
- OCR, codes, tables, regions and other visual modules may reveal information visible in pixels, regardless of image metadata. For instance, a QR value is not just an indicator that a code exists.
- A text character budget omits complete sections after extraction. It is not a privacy filter. JSON returns all selected evidence and an MCP JSON result can include both native and text copies.

## Share a selected field

For a question about color or brightness, extract only what is needed, then pass the data fields (not the full descriptor or tool response) to your model:

```python
from blindsight import extract

result = extract("original.jpg", modules=["stats"]).get("stats")
if result.available:
    model_evidence = {"brightness": result.data["brightness"]}
    # Send only model_evidence to the model.
```

For CLI use `blindsight original.jpg -m stats -f json` and select the needed JSON fields in your application. In MCP read one JSON representation, not both. Keep availability, truncation and relevant coordinate metadata when they matter to the question. [Actual byte and budget measurements](../../benchmark/budget-feasibility/README.md).

This excludes the source label and EXIF output. It does not guarantee that any other selected field is safe to share; inspect what you send. If the model needs OCR or code values, check those separately. Replacing the source label alone does not remove EXIF or visible text.

## Use a neutral local image when appropriate

For a **known opaque RGB JPEG**, you can make a separate, metadata-free, display-oriented PNG using Pillow (already a dependency). The new file has its own coordinate frame, so do not interpret its boxes as encoded original-image coordinates. This does not perform ICC color management or general animation, alpha, high-depth or TIFF conversion.

```python
from PIL import Image, ImageOps

with Image.open("original.jpg") as original:
    if original.format != "JPEG" or original.mode != "RGB":
        raise ValueError("This recipe is for ordinary opaque RGB JPEGs only")
    rgb = ImageOps.exif_transpose(original).convert("RGB")
    proxy = Image.frombytes("RGB", rgb.size, rgb.tobytes())
    with open("image.png", "xb") as output:  # Refuse to overwrite.
        proxy.save(output, format="PNG")
```

Analyze `image.png` with only the required modules. The new PNG does not carry the original EXIF or textual metadata, but its pixels still depict the original content. The method does not blur names, faces, codes or anything else visible in the image.

## Using MCP

A local path or URL is echoed as the source label. In successful extraction, a data URI or bare base64 image gets a neutral label instead; however, the client's tool arguments may expose the original path, URL or entire inline image. Do not pass secret-bearing URLs or any original material to a client or model that should not see it. Prefer local preprocessing and share only inspected evidence fields, not both JSON representations. Use trusted clients with appropriate file/network permissions and leave arbitrary plugins disabled unless you trust their code.

For malformed inline images, Blindsight replaces known server-generated temp filenames in image-processing errors with `<temporary image>`, including ordinary Python quoting of filenames. This does not cover every nested or custom exception representation. Caller-supplied paths, URLs and other error details are not generally redacted. Client logs and other transports may have their own behavior.

These are practical boundaries, not a general redaction or security guarantee. [Synthetic canary audit and exact evidence](../../benchmark/model-handoff-metadata/README.md).
