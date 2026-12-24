"""Bounded Linux CPU comparison on generated images. See README.md for commands."""
from __future__ import annotations

import json
import resource
import statistics
import sys
import time
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

from blindsight import extract

ROOT = Path("benchmark/out/probe")
TEXT = ["Order 5832", "Total 47.25", "Payment received"]
CELLS = [["Item", "Count", "Price"], ["Tea", "2", "14.00"],
         ["Milk", "3", "27.50"], ["Total", "5", "41.50"]]
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
NEG = ["flat", "noise", "stripes"]
OCR = ["clean", "tiny", "inverse", "tilt", "shaded", "columns"]
TABLES = ["ruled", "thick", "rotated", "unruled"]
CODES = ["qr", "smallqr", "ean", "ean90", "code128", "sample", "sample40"]
VISUAL = ["bars", "button", "ring", "separate", "touch", "alpha", "meta"]
CASES = OCR + TABLES + CODES + VISUAL + NEG


def path(name):
    return ROOT / (name + ".png")


def generate():
    """One-factor stress cases, including no-text and no-grid controls."""
    import barcode
    import qrcode
    from barcode.writer import ImageWriter

    ROOT.mkdir(parents=True, exist_ok=True)
    for name in OCR:
        im = Image.new("L", (540, 210), 255)
        d = ImageDraw.Draw(im)
        font = ImageFont.truetype(FONT, 10 if name == "tiny" else 23)
        for r, line in enumerate(TEXT):
            d.text((25, 20 + r * 55), line, font=font, fill=0)
            if name == "columns":
                d.text((335, 20 + r * 55), ["Alpha", "Bravo", "Delta"][r], font=font, fill=0)
        if name == "tilt":
            im = im.rotate(12, expand=True, fillcolor=255, resample=Image.Resampling.BICUBIC)
        if name == "inverse":
            im = ImageOps.invert(im)
        if name == "shaded":
            im = Image.fromarray((np.linspace(70, 250, 540) - (255 - np.array(im)) * .18).astype("uint8"))
        im.save(path(name))

    for name in TABLES:
        im = Image.new("L", (530, 304), 255)
        d = ImageDraw.Draw(im)
        for i in range(5):
            y = 40 + i * 56
            if name != "unruled":
                d.line((40, y, 490, y), fill=0, width=5 if name == "thick" else 2)
                if i < 4:
                    x = 40 + i * 150
                    d.line((x, 40, x, 264), fill=0, width=5 if name == "thick" else 2)
            if i < 4:
                for j, value in enumerate(CELLS[i]):
                    d.text((52 + j * 150, y + 16), value, font=ImageFont.truetype(FONT, 20), fill=0)
        if name == "rotated":
            im = im.rotate(4, expand=True, fillcolor=255, resample=Image.Resampling.BICUBIC)
        im.save(path(name))

    for name, size in [("qr", 7), ("smallqr", 2)]:
        qr = qrcode.QRCode(box_size=size)
        qr.add_data("FACT-5832")
        qr.make_image().convert("RGB").save(path(name))
    for name, value in [("ean", "590123412345"), ("code128", "FACT-5832")]:
        im = barcode.get("ean13" if name == "ean" else name, value, writer=ImageWriter()).render(
            {"write_text": False})
        im.save(path(name))
        if name == "ean":
            im.transpose(Image.Transpose.ROTATE_90).save(path("ean90"))
    # Repo-generated EAN with printed digits. The 40% scale is a known diagnostic.
    sample = cv2.imread("examples/images/barcode.png")
    cv2.imwrite(str(path("sample")), sample)
    cv2.imwrite(str(path("sample40")), cv2.resize(sample, None, fx=.4, fy=.4))
    Image.new("L", (360, 180), 255).save(path("flat"))
    Image.fromarray(np.random.default_rng(17).integers(0, 256, (180, 360), dtype=np.uint8)).save(path("noise"))
    Image.fromarray(np.tile((np.arange(360) % 8 < 4).astype("uint8") * 255, (180, 1))).save(path("stripes"))
    for name in VISUAL:
        im = Image.new("RGB", (600, 360), "white")
        d = ImageDraw.Draw(im)
        if name == "bars":
            for i, (h, color) in enumerate(zip([100, 200, 140, 250], ["blue", "orange", "green", "red"])):
                d.rectangle((55 + 130*i, 300-h, 130 + 130*i, 300), fill=color)
        if name in ("button", "ring"):
            d.rectangle((120, 100, 480, 260), outline="blue", width=20,
                        fill="blue" if name == "button" else None)
            d.text((248, 158), "SAVE", font=ImageFont.truetype(FONT, 36),
                   fill="white" if name == "button" else "black")
        if name in ("separate", "touch"):
            d.rectangle((60, 110, 250, 240), fill="blue")
            x = 250 if name == "touch" else 350
            d.ellipse((x, 110, x+130, 240), fill="red")
        if name == "alpha":
            im = Image.new("RGBA", im.size, (255, 0, 0, 0))
            ImageDraw.Draw(im).rectangle((280, 150, 320, 210), fill="blue")
        if name == "meta":
            # Blank portrait with a nested capture date distinct from modification.
            exif = Image.Exif()
            exif[274], exif[271], exif[306] = 1, "Synthetic", "2024:07:08 00:00:00"
            exif[34665] = {36867: "2023:01:02 00:00:00"}
            im.transpose(Image.Transpose.ROTATE_90).save(path(name), exif=exif)
            assert Image.open(path(name)).getexif().get_ifd(34665)[36867].startswith("2023")
            continue
        im.save(path(name))


def elapsed(fn):
    start = time.perf_counter_ns()
    result = fn()
    return result, round((time.perf_counter_ns() - start) / 1e6, 3)


def line_filter(original, joint):
    def strip(image, **kwargs):
        g = np.array(image.convert("L"))
        # Compare sequential erasure to deriving both masks on untouched pixels.
        src = g.copy() if joint else g
        for shape in [(image.width // 3, 1), (1, image.height // 3)]:
            lines = cv2.morphologyEx(255 - src, cv2.MORPH_OPEN,
                                     cv2.getStructuringElement(cv2.MORPH_RECT, shape))
            g[lines > 128] = 255
        return original(g, config="--psm 6", **kwargs)

    return strip


def extension():
    """Exploratory stress sweep after the initial probes, with fresh payloads."""
    import barcode
    import qrcode
    import zxingcpp
    from barcode.writer import ImageWriter
    from blindsight.context import load_context
    from blindsight.modules import tables

    def cv(file):
        return [c["value"] for c in extract(file, ["codes"]).get("codes").data["codes"]]

    def zx(file):
        return [c.text for c in zxingcpp.read_barcodes(load_context(file).gray)]

    def grid(file):
        result = extract(file, ["tables"]).get("tables").data["tables"]
        return result[0]["cells"] if len(result) == 1 else None

    original = tables.pytesseract.image_to_data
    records = []
    for kind in ["ean13", "code128", "qr"]:
        for i in range(8):
            payload = f"SYN-{611 + 13*i}"
            if kind == "qr":
                qr = qrcode.QRCode(box_size=2 + i % 4)
                qr.add_data(payload)
                im = qr.make_image().convert("RGB")
            else:
                raw = str(731000000000 + 937 * i) if kind == "ean13" else payload
                obj = barcode.get(kind, raw, writer=ImageWriter())
                payload = obj.get_fullcode()
                im = obj.render({"write_text": False, "dpi": [150, 200, 250, 300][i % 4]})
            if i >= 4:
                im = im.transpose(Image.Transpose.ROTATE_90)
            f = str(path(f"{kind}-{i}"))
            im.save(f)
            funcs = [cv, zx] if i % 2 == 0 else [zx, cv]
            for fn in funcs:
                out, ms = elapsed(lambda: fn(f))
                records.append([kind, i, fn.__name__, ms, [payload], out])
    for i in range(12):
        rows, cols = 3 + i % 3, 3
        width, height = 140, 54
        im = Image.new("L", (80 + cols*width, 80 + rows*height), 255)
        d = ImageDraw.Draw(im)
        expected = []
        thickness = (1, 2, 4, 6)[i // 3]
        for j in range(cols + 1):
            x = 40 + j * width
            d.line((x, 40, x, 40 + rows*height), fill=0, width=thickness)
        for j in range(rows + 1):
            y = 40 + j * height
            d.line((40, y, 40 + cols*width, y), fill=0, width=thickness)
            if j < rows:
                values = [["Oak", "Pine", "Birch", "Maple", "Cedar"][j],
                          str(11 + j + i), f"{23 + j*7 + i}.50"]
                expected.append(values)
                for k, v in enumerate(values):
                    d.text((54+k*width, y+13), v, font=ImageFont.truetype(FONT, 16 + 2*(i % 3)), fill=0)
        f = str(path(f"grid-{i}"))
        im.save(f)
        for method in (["base", "joint"] if i % 2 == 0 else ["joint", "base"]):
            tables.pytesseract.image_to_data = original if method == "base" else line_filter(original, True)
            try:
                out, ms = elapsed(lambda: grid(f))
            finally:
                tables.pytesseract.image_to_data = original
            records.append(["grid", i, method, ms, expected, out])
    (ROOT / "extension.json").write_text(json.dumps(records))
    for kind, method in sorted({(r[0], r[2]) for r in records}):
        subset = [r for r in records if (r[0], r[2]) == (kind, method)]
        print(kind, method, "exact", sum(r[4] == r[5] for r in subset), "/", len(subset),
              "median ms", statistics.median(r[3] for r in subset))
        if kind == "grid":
            for j in range(0, 12, 3):
                print("exact grids", sum((out or []) == ref for _, _, _, _, ref, out in subset[j:j+3]),
                      "exact cells", sum(v == (out[a][b] if out and len(out) > a and len(out[a]) > b else "")
                                          for _, _, _, _, ref, out in subset[j:j+3]
                                          for a, row in enumerate(ref) for b, v in enumerate(row)), "/ 36")
        else:
            print("nonempty errors", sum(bool(r[5]) and r[4] != r[5] for r in subset))


def compare(mode):
    """Measure file through returned data. Record raw runs to retain outliers."""
    api = None
    if mode == "native":
        import tesserocr
        api, startup = elapsed(lambda: tesserocr.PyTessBaseAPI(
            path="/usr/share/tesseract-ocr/5/tessdata", lang="eng", psm=tesserocr.PSM.AUTO))
        print("native init ms", startup)
    if mode == "zxing":
        import zxingcpp
    if mode in ("block", "adaptive", "auto"):
        import pytesseract

    if mode in ("strip", "joint"):
        # Isolate line removal. Keep Blindsight's own detection and cell assignment.
        from blindsight.modules import tables
        original = tables.pytesseract.image_to_data

        tables.pytesseract.image_to_data = line_filter(original, mode == "joint")

    def run(name):
        file = str(path(name))
        if mode in ("strip", "joint"):
            return extract(file, modules=["tables"]).get("tables").data
        if mode == "skew":
            from blindsight.modules import ocr
            with Image.open(file) as im:
                g = ocr._to_gray(im)
                angle = ocr._estimate_skew(g)
                if angle:
                    im, _ = ocr._deskew_pass(g, angle)
                return ocr.pytesseract.image_to_string(im)
        if mode == "component":
            # Count non-white connected regions by coarse color on clean graphics.
            from blindsight.context import load_context
            rgb = load_context(file).rgb
            key = (rgb >> 6).astype("int32") @ np.array([16, 4, 1], dtype="int32")
            out = []
            for k in np.unique(key):
                if k != 63:
                    _, _, stats, _ = cv2.connectedComponentsWithStats((key == k).astype("uint8"))
                    out.extend([int(a) for a in stats[1:, 4] if a > .01 * key.size])
            return out
        if mode in ("full", "focus"):
            modules = None
            if mode == "focus":
                modules = (["ocr"] if name in OCR else ["tables"] if name in TABLES else
                           ["codes"] if name in CODES + NEG else ["exif"] if name == "meta" else
                           ["ocr", "regions"] if name in ("button", "ring") else
                           ["colors"] if name == "alpha" else ["regions", "shapes"])
            result = extract(file, modules=modules)
            assert all(r.available for r in result.results), name
            return dict(text=result.to_text(), data=result.to_json()["modules"])
        if mode in ("typed", "zxing"):
            from blindsight.context import load_context
            ctx = load_context(file)
            if mode == "zxing":
                return [[str(c.format), c.text] for c in zxingcpp.read_barcodes(ctx.gray)]
            from blindsight.modules.codes import _decode_qr
            bgr = ctx.bgr.copy()
            out = [[c["type"], c["value"]] for c in _decode_qr(bgr)]
            ok, values, types, _ = cv2.barcode.BarcodeDetector().detectAndDecodeWithType(bgr)
            if ok:
                out.extend([[t, v] for t, v in zip(types, values) if v])
            return out
        with Image.open(file) as im:
            if api is not None:
                api.SetImage(im)
                return api.GetUTF8Text()
            if mode == "adaptive":
                gray = cv2.resize(np.asarray(im.convert("L")), None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
                im = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                           cv2.THRESH_BINARY, 31, 9)
            return pytesseract.image_to_string(im, config="" if mode == "auto" else "--psm 6")

    cases = CASES if mode in ("full", "focus") else (
        CODES + NEG if mode in ("typed", "zxing") else OCR + NEG)
    if mode in ("strip", "joint"):
        cases = TABLES + NEG
    if mode == "component":
        cases = ["separate", "touch", "bars"] + NEG
    run(cases[0])
    for name in cases:
        samples = [elapsed(lambda: run(name)) for _ in range(3)]
        output = samples[0][0]
        assert all(x == output for x, _ in samples), (name, "unstable")
        row = dict(ms=[t for _, t in samples], output=output)
        (ROOT / f"{name}.{mode}.json").write_text(json.dumps(row))
    if api is not None:
        api.End()
    print(mode, "self/child high water KiB", resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
          resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)


def summary():
    """Summarize independent mode processes, keeping per-image trials auditable."""
    import tiktoken
    enc = tiktoken.get_encoding("o200k_base")
    median = statistics.median

    def read(name, mode):
        return json.loads((ROOT / f"{name}.{mode}.json").read_text())

    def output(name, mode):
        return read(name, mode)["output"]

    def module(name, key, mode="full"):
        return output(name, mode)["data"][key]["data"]

    def times(names, mode):
        return [median(read(n, mode)["ms"]) for n in names]

    # Plain numeric timings and token counts. Never save input images to git.
    import csv
    with (ROOT / "timings.csv").open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["fixture", "mode", "ms1", "ms2", "ms3", "tokens"])
        for n in CASES:
            for mode in ["full", "focus", "auto", "block", "adaptive", "skew", "native",
                         "strip", "joint", "component", "typed", "zxing"]:
                if (ROOT / f"{n}.{mode}.json").exists():
                    row = read(n, mode)
                    count = len(enc.encode(row["output"]["text"])) if mode in ("full", "focus") else ""
                    writer.writerow([n, mode, *row["ms"], count])
        for kind, i, method, ms, ref, result in json.loads((ROOT / "extension.json").read_text()):
            writer.writerow([f"{kind}-{i}", method, ms, "", "", ""])

    for n in CASES:
        for k in output(n, "focus")["data"]:
            assert module(n, k) == module(n, k, "focus")
    for names in [CASES, OCR, TABLES, CODES, VISUAL, NEG]:
        for mode in ["full", "focus"]:
            tokens = [len(enc.encode(output(n, mode)["text"])) for n in names]
            ms = times(names, mode)
            print(names[0], len(names), mode, "ms p50/max", median(ms), max(ms),
                  "tokens p50/sum", median(tokens), sum(tokens))
    for mode in ["focus", "auto", "block", "adaptive", "skew", "native"]:
        def text(n):
            return module(n, "ocr")["text"] if mode == "focus" else output(n, mode)

        def exact(n):
            target = TEXT + (["Alpha Bravo Delta"] if n == "columns" else [])
            return " ".join(text(n).split()) == " ".join(target)

        print(mode, "exact", [n for n in OCR if exact(n)], "total field",
              sum("47.25" in text(n).split() for n in OCR),
              "false text", [n for n in NEG if text(n).strip()], "ms", median(times(OCR, mode)))
    for mode in ["focus", "typed", "zxing"]:
        print(mode, "ms", median(times(CODES, mode)))
        for n in CODES + NEG:
            print(n, module(n, "codes")["codes"] if mode == "focus" else output(n, mode))
    for mode in ["focus", "strip", "joint"]:
        for n in TABLES + NEG:
            t = module(n, "tables") if mode == "focus" else output(n, mode)
            if t["count"]:
                cells = t["tables"][0]["cells"]
                print(mode, n, "exact cells", sum(v == CELLS[i][j] for i, row in enumerate(cells)
                                                 for j, v in enumerate(row)), times([n], mode))
    for n in ["separate", "touch", "bars"] + NEG:
        print(n, "shape/component counts", module(n, "shapes")["count"], len(output(n, "component")))
    for n in VISUAL + ["tilt", "qr", "smallqr", "thick"]:
        print(n, module(n, "ocr")["text"], module(n, "ocr")["confidence"],
              times([n], "full"), times([n], "focus"))


def smoke():
    """Exercise installed commands and the local MCP stdio transport."""
    import subprocess

    def cli(*args, status=0, env=None):
        proc = subprocess.run(args, text=True, capture_output=True, timeout=15, env=env)
        assert proc.returncode == status, (args, proc.stderr)
        return proc.stdout

    target = str(path("qr"))
    expected = extract(target, ["codes"]).to_json()
    for prefix in [[sys.executable, "blindsight.py"], [sys.executable, "-m", "blindsight"], ["blindsight"]]:
        assert json.loads(cli(*prefix, target, "-m", "codes", "-f", "json")) == expected
    cli("blindsight", target, "-m", "typo", status=2)
    assert not extract(target, ["typo"]).results
    missing = json.loads(cli(sys.executable, "-m", "blindsight", str(path("ruled")),
                             "-m", "ocr,tables", "-f", "json", env={"PATH": ""}))["modules"]
    assert not missing["ocr"]["available"] and missing["tables"]["available"]
    assert missing["tables"]["data"]["tables"][0]["cells"] is None

    calls = [
        ("capabilities", {}),
        ("describe_image", dict(source=target, modules=["codes"], format="json")),
        ("read_text", dict(source=str(path("ruled")), include_positions=True)),
        ("inspect_region", dict(source=str(path("button")), x0=.24, x1=.76, y0=.36, y1=.64,
                                modules=["ocr"])),
        ("describe_image", dict(source=target, modules=["typo"])),
    ]
    frames = [dict(method="initialize", id=1, params=dict(protocolVersion="2025-06-18",
                   capabilities={}, clientInfo=dict(name="probe", version="1"))),
              dict(method="notifications/initialized"), dict(method="tools/list", id=2)]
    frames += [dict(method="tools/call", id=i, params=dict(name=n, arguments=a))
               for i, (n, a) in enumerate(calls, 3)]
    payload = "".join(json.dumps(dict(jsonrpc="2.0", **f)) + "\n" for f in frames)
    for cmd in [["blindsight-mcp"], [sys.executable, "-m", "blindsight.mcp_server"]]:
        raw = subprocess.run(cmd, input=payload, check=True, text=True,
                             capture_output=True, timeout=20).stdout
        replies = {o["id"]: o["result"] for o in map(json.loads, raw.splitlines())}
        assert replies[1]["protocolVersion"] == "2025-06-18"
        assert len(replies[2]["tools"]) == 4 and replies[7]["isError"]
        assert not any(replies[i]["isError"] for i in range(3, 7))
        assert json.loads(replies[4]["content"][0]["text"]) == expected
        assert "41.50" in replies[5]["content"][0]["text"]
        assert "SAVE" in replies[6]["content"][0]["text"]
        print(cmd, replies[6]["content"][0]["text"])


if __name__ == "__main__":
    cv2.setNumThreads(1)
    if sys.argv[1] == "generate":
        generate()
    elif sys.argv[1] == "summary":
        summary()
    elif sys.argv[1] == "extension":
        extension()
    elif sys.argv[1] == "smoke":
        smoke()
    else:
        compare(sys.argv[1])
