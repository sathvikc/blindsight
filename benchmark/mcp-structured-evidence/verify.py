"""Installed transport check: run from outside the repository with the chosen wheel.

Usage: python verify.py --assets /path/to/public-inputs --out /path/to/result.json
Add --candidate for the new version; compare the two result JSON files.
The four public files are hash-pinned in the referenced existing manifests.
No source image is fetched by this script.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

import jsonschema
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
PUBLIC = {
    "cdc-562-2.png": "e7cf35cffaec5e6fb3c240499341a3bf86a2d5409c944282f32bf2094de1e7cc",
    "cdc-556-1.png": "b801ad156b31ea540b73bfe8fa80587dc5bdb47727f06d39a1b35bd40e50e228",
    "yellowstone.jpg": "ef81d1f0c3a29ab768ca01f2710b4696276cf9a3fba04c29f7322ead298874b4",
    "appalachian.jpg": "12d8b3a4d4e50fca863ff79a815ff0258ae56ec021e8d2aadf5bd930d5d86e7f",
}


def prepare(assets):
    for name, expected in PUBLIC.items():
        assert hashlib.sha256((assets / name).read_bytes()).hexdigest() == expected, name
    work = assets / "generated"
    work.mkdir(exist_ok=True)
    with Image.open(assets / "yellowstone.jpg") as im:
        patch = im.convert("RGB").crop((90, 90, 390, 390))
        patch.save(work / "crop.png")
        changed = patch.copy()
        ImageDraw.Draw(changed).rectangle((120, 120, 155, 155), fill="red")
        changed.save(work / "changed.png")
        dup = Image.new("RGB", (660, 330), "#dadada")
        dup.paste(patch, (10, 10))
        dup.paste(patch, (340, 10))
        dup.save(work / "duplicate.png")
    with Image.open(assets / "appalachian.jpg") as im:
        im.convert("RGB").crop((0, 0, 300, 300)).save(work / "unrelated.png")
    blank = Image.new("RGB", (400, 300), "white")
    blank.save(work / "blank.png")
    cap = Image.new("RGB", (50, 50), "white")
    d = ImageDraw.Draw(cap)
    for y in range(0, 50, 3):
        for x in range(0, 50, 3):
            d.point((x, y), "black")
    cap.save(work / "cap.png")
    dense = Image.new("RGB", (900, 850), "white")
    draw = ImageDraw.Draw(dense)
    font = ImageFont.truetype("DejaVuSans.ttf", 22)
    for row in range(24):
        draw.text((20, 15 + 33 * row), f"Row {row:02d} Balance Total Amount Date Reference", font=font, fill="black")
    dense.save(work / "dense.png")
    alpha = Image.new("RGBA", (80, 80), (0, 0, 255, 0))
    ImageDraw.Draw(alpha).rectangle((20, 20, 50, 50), fill=(255, 0, 0, 128))
    alpha.save(work / "alpha.png")
    return work


def cases(assets, work):
    example = ROOT / "examples"
    image = example / "images"
    view = example / "viewport-overlap"
    def describe(name, path, modules, **options):
        args = {"source": str(path), "modules": modules, **options}
        cli = [str(path), "-m", ",".join(modules), "-f", "json"]
        for field, value in options.items():
            cli.append("--" + field.replace("_", "-"))
            if value is not True:
                cli.append(str(value))
        return name, "describe_image", args, cli
    def pair(name, tool, a, b, flag):
        keys = ("first", "second") if tool == "measure_viewport_overlap" else ("query", "reference")
        return name, tool, dict(zip(keys, (str(a), str(b)))), [str(a), flag, str(b), "-f", "json"]
    def color(name, path, value):
        return name, "measure_color_regions", {"source": str(path), "color": value}, [str(path), "--measure-color", value, "-f", "json"]
    return [
        describe("government-chart-1", assets/"cdc-562-2.png", ["stats","colors","regions","ocr"], ocr_word_extents=True),
        describe("government-chart-2", assets/"cdc-556-1.png", ["stats","colors","regions"]),
        describe("usgs-waterfall", assets/"yellowstone.jpg", ["stats","colors","regions","exif"]),
        describe("usgs-second-photo", assets/"appalachian.jpg", ["stats","colors"]),
        describe("receipt", image/"receipt.png", ["ocr","tables"], ocr_order="engine"),
        describe("dense-ocr-limit", work/"dense.png", ["ocr"], ocr_word_extents=True, ocr_word_limit=80),
        describe("alpha", work/"alpha.png", ["stats","colors"]),
        describe("qr", image/"qr_code.png", ["codes"]),
        describe("diagram", example/"scoped-diagram"/"whole.png", ["diagram","containment","scoped_diagram"]),
        describe("animation", example/"animation-frames"/"status.gif", ["stats","colors"], frame_index=2),
        describe("oriented", example/"display-coordinates"/"order-encoded.jpg", ["stats","colors"], coordinate_frame="display"),
        ("crop-display", "inspect_region", {"source":str(example/"display-coordinates"/"order-encoded.jpg"),
            "coordinate_frame":"display", "modules":["stats","colors"], "x0":.1,"y0":.1,"x1":.9,"y1":.75}, None),
        pair("locate-photo", "locate_image", work/"crop.png",assets/"yellowstone.jpg","--locate-in"),
        pair("locate-blank", "locate_image", work/"blank.png",assets/"yellowstone.jpg","--locate-in"),
        pair("locate-duplicate", "locate_image", work/"crop.png",work/"duplicate.png","--locate-in"),
        pair("compare-photo", "compare_images", work/"changed.png",assets/"yellowstone.jpg","--compare-to"),
        pair("compare-unrelated", "compare_images", work/"unrelated.png",assets/"yellowstone.jpg","--compare-to"),
        pair("occurrences-photo", "find_occurrences", work/"crop.png",work/"duplicate.png","--find-occurrences-in"),
        pair("occurrences-unrelated", "find_occurrences", work/"unrelated.png",assets/"yellowstone.jpg","--find-occurrences-in"),
        pair("viewport-positive", "measure_viewport_overlap", view/"first.png", view/"second.png","--overlap-with"),
        pair("viewport-identical", "measure_viewport_overlap", view/"first.png", view/"first.png","--overlap-with"),
        pair("viewport-mismatch", "measure_viewport_overlap", view/"first.png",work/"blank.png","--overlap-with"),
        color("color-real", assets/"cdc-562-2.png", "#ffffff"),
        color("color-empty", work/"blank.png", "#010203"),
        color("color-cap", work/"cap.png", "#000000"),
        color("color-animation-abstain", example/"animation-frames"/"status.gif", "#ffffff"),
    ]


def supplemental(assets, work):
    """Explicit within-limit real patch and color positives; retain cap results."""
    with Image.open(work/"crop.png") as im:
        im.crop((40, 40, 220, 220)).save(work/"small-crop.png")
    with Image.open(work/"unrelated.png") as im:
        im.crop((40, 40, 220, 220)).save(work/"small-unrelated.png")
    def pair(name, query, reference):
        return name, "find_occurrences", {"query":str(query), "reference":str(reference)}, [
            str(query), "--find-occurrences-in", str(reference), "-f", "json"]
    chart = str(assets/"cdc-562-2.png")
    return [
        pair("occurrences-within-limit", work/"small-crop.png", work/"duplicate.png"),
        pair("occurrences-within-limit-unrelated", work/"small-unrelated.png", assets/"yellowstone.jpg"),
        ("color-real-navy", "measure_color_regions", {"source":chart, "color":"#002b5c", "min_pixels":16},
         [chart, "--measure-color", "#002b5c", "--color-min-pixels", "16", "-f", "json"]),
    ]


def session(command, rows, version, strict, fmt):
    env = dict(os.environ, BLINDSIGHT_MCP_JSON_ONLY="1" if strict else "0")
    inputs = [{"jsonrpc":"2.0","id":1,"method":"initialize",
               "params":{"protocolVersion":version,"capabilities":{},"clientInfo":{"name":"evidence","version":"1"}}},
              {"jsonrpc":"2.0","method":"notifications/initialized"},
              {"jsonrpc":"2.0","id":2,"method":"tools/list"}]
    for i, (_, tool, args, _) in enumerate(rows, 3):
        args = {**args, **({"format":fmt} if fmt else {})}
        inputs.append({"jsonrpc":"2.0","id":i,"method":"tools/call",
                       "params":{"name":tool,"arguments":args}})
    before = time.perf_counter()
    output = subprocess.run(command, input="".join(json.dumps(r)+"\n" for r in inputs),
                            text=True, check=True, capture_output=True, env=env, timeout=240)
    frames = [json.loads(line)["result"] for line in output.stdout.splitlines()]
    sizes = [len(line.encode())+1 for line in output.stdout.splitlines()]
    assert len(frames) == len(rows)+2 and frames[0]["protocolVersion"] == version
    return frames[1]["tools"], frames[2:], sizes[2:], time.perf_counter()-before


async def official(command, rows):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    params = StdioServerParameters(command=command[0], args=command[1:],
                                  env=dict(os.environ, BLINDSIGHT_MCP_JSON_ONLY="1"))
    async with stdio_client(params) as (reader, writer):
        async with ClientSession(reader, writer) as client:
            init = await client.initialize()
            assert init.protocolVersion == "2025-06-18"
            tools = (await client.list_tools()).tools
            assert sum(tool.outputSchema is not None for tool in tools) == 7
            for _, name, args, _ in rows:
                result = await client.call_tool(name, args)
                assert not result.isError and result.structuredContent is not None
                assert result.structuredContent == json.loads(result.content[0].text)
            read = await client.call_tool("read_text", {"source":str(ROOT/"examples"/"images"/"receipt.png")})
            capabilities = await client.call_tool("capabilities", {})
            assert not read.isError and read.structuredContent is None
            assert not capabilities.isError and capabilities.structuredContent is None
            failed = await client.call_tool("measure_color_regions", {"source":"/missing","color":"red"})
            assert failed.isError and failed.structuredContent is None


def api(tool, args):
    import blindsight
    args = dict(args)
    if tool == "describe_image":
        return blindsight.extract(args.pop("source"), **args).to_json()
    if tool == "inspect_region":
        return None
    return getattr(blindsight, tool)(**args)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--candidate", action="store_true")
    parser.add_argument("--supplemental", action="store_true", help="Three within-limit positive/negative cases")
    parser.add_argument("--bin", type=Path, help="Entry-point directory if installed via pip --target")
    opts = parser.parse_args()
    # Keep Tesseract's existing 10-second per-pass timeout from being
    # confounded by oversubscribed OpenMP threads on this test computer.
    os.environ.setdefault('OMP_THREAD_LIMIT', '1')
    work = prepare(opts.assets.resolve())
    rows = (supplemental if opts.supplemental else cases)(opts.assets.resolve(), work)
    # All input rasters, including deterministic derivatives, must exist.
    for _, _, args, _ in rows:
        for field in ("source", "query", "reference", "first", "second"):
            if field in args:
                assert Path(args[field]).is_file(), args[field]
    import blindsight
    assert str(ROOT) not in blindsight.__file__, blindsight.__file__
    bin_dir = opts.bin or Path(sys.executable).parent
    command = [str(bin_dir/"blindsight-mcp")]
    cli = str(bin_dir/"blindsight")
    variants = [
        ("modern-json", "2025-06-18", False, "json"),
        ("modern-text", "2025-06-18", False, "text"),
        ("legacy-json", "2025-03-26", True, "json"),
        ("legacy2-json", "2024-11-05", True, "json"),
    ]
    if opts.candidate:
        variants += [("strict-json", "2025-06-18", True, None)]
    result = {"version":blindsight.__version__, "inputs":{}, "sessions":{}, "cases":{}}
    for _, _, args, _ in rows:
        for field in ("source", "query", "reference", "first", "second"):
            if field in args:
                path = Path(args[field])
                result["inputs"][str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
    for label, version, strict, fmt in variants:
        tools, outputs, sizes, seconds = session(command, rows, version, strict, fmt)
        schema = {t["name"]:t["outputSchema"] for t in tools if "outputSchema" in t}
        assert len(schema) == (7 if label == "strict-json" else 0)
        result["sessions"][label] = {"seconds":seconds, "response_bytes":sum(sizes),
                                      "tool_schema_bytes":len(json.dumps(tools)), "max_response_bytes":max(sizes)}
        for (name, tool, args, flags), output, size in zip(rows, outputs, sizes):
            assert not output["isError"], (name, output)
            text = output["content"][0]["text"]
            data = json.loads(text) if fmt != "text" else None
            native = output.get("structuredContent")
            if opts.candidate and label in ("modern-json","strict-json"):
                assert native == data and isinstance(native, dict)
            else:
                assert native is None
            if schema:
                jsonschema.validate(native, schema[tool])
            case = result["cases"].setdefault(name, {})
            case[label] = {"text_sha256":hashlib.sha256(text.encode()).hexdigest(), "bytes":size}
            if data is not None:
                case[label]["data"] = data
            if label == "modern-json" and flags:
                cli_data = json.loads(subprocess.check_output([cli,*flags], text=True))
                py_data = json.loads(json.dumps(api(tool,args)))
                assert cli_data == data == py_data, (name,"entrypoint mismatch")
                case["python_cli_parity"] = True
    if opts.candidate:
        asyncio.run(official(command, rows))
        result["official_sdk_validated"] = len(rows)
    result["peak_child_rss_kib"] = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    opts.out.write_text(json.dumps(result, indent=2)+"\n")


if __name__ == "__main__":
    main()
