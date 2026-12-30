"""Check built archives; compare installed Python, CLI and MCP on one known raster."""
from __future__ import annotations

import json
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from email.parser import BytesParser
from importlib import metadata
from importlib.util import find_spec
from pathlib import Path, PurePosixPath

from PIL import Image

import blindsight


def require(condition, message):
    if not condition:
        raise SystemExit(message)



def check_license(headers, contents, expected, artifact):
    require(headers.get_all("License-Expression") == ["MIT"], f"{artifact}: expected one MIT license expression.")
    require(headers.get_all("License-File") == ["LICENSE"], f"{artifact}: expected one LICENSE file.")
    require(headers.get_all("License") is None, f"{artifact}: unexpected legacy License field.")
    require(contents == expected, f"{artifact}: license text differs from the repository.")


def main():
    dist = Path(sys.argv[1]).resolve()
    (wheel,) = dist.glob("*.whl")
    (sdist,) = dist.glob("*.tar.gz")
    repo = Path(__file__).resolve().parents[1]
    require(not Path(blindsight.__file__).resolve().is_relative_to(repo),
            "Expected an installed wheel, not the source checkout.")
    version = metadata.version("blindsight")
    license_text = (repo / "LICENSE").read_bytes()
    info = f"blindsight-{version}.dist-info"
    installed = metadata.distribution("blindsight")
    check_license(installed.metadata, installed.locate_file(f"{info}/licenses/LICENSE").read_bytes(),
                  license_text, "installation")
    require(blindsight.__version__ == version, "Installed runtime and metadata versions differ.")
    source_files = {p.relative_to(repo).as_posix() for p in (repo / "blindsight").rglob("*.py")}
    with zipfile.ZipFile(wheel) as archive:
        check_license(BytesParser().parsebytes(archive.read(f"{info}/METADATA")),
                      archive.read(f"{info}/licenses/LICENSE"), license_text, "wheel")
        payload = set()
        for member in archive.namelist():
            if member.startswith(f"blindsight-{version}.dist-info/"):
                continue
            payload.add(member)
        require(payload == source_files, f"Unexpected or missing wheel files: {payload ^ source_files}")
        for name in payload:
            require(archive.read(name) == (repo / name).read_bytes(), f"Wheel source mismatch: {name}")
    with tarfile.open(sdist) as archive:
        names = {PurePosixPath(m.name) for m in archive}
        root = f"blindsight-{version}"
        check_license(BytesParser().parsebytes(archive.extractfile(f"{root}/PKG-INFO").read()),
                      archive.extractfile(f"{root}/LICENSE").read(), license_text, "source archive")
        require(all(p.parts[0] == root for p in names), "Unexpected sdist root.")
        require(all(not (len(p.parts) > 1 and p.parts[1] in {"evidence", "benchmark", "examples", ".github", "graphify-out"}) for p in names),
                "Internal evidence or checkout-only files entered the sdist.")
        require(all(PurePosixPath(root, p) in names for p in payload), "sdist misses shipped Python files.")
    require(find_spec("pytesseract") is None and find_spec("zxingcpp") is None,
            "Use a clean base-only wheel environment for the optional-reader check.")
    with tempfile.TemporaryDirectory() as scratch:
        directory = Path(scratch)
        file = directory / "panel.png"
        Image.new("RGB", (12, 8), (100, 120, 140)).save(file)
        api = blindsight.extract(str(file), modules=["stats"]).to_json()
        def run(command, args=(), stdin=None):
            entry = Path(sys.executable).with_name(command)
            return subprocess.run([str(entry), *args], cwd=directory, text=True, input=stdin,
                                  capture_output=True, check=True, timeout=30).stdout
        cli = json.loads(run("blindsight", [str(file), "-m", "stats", "-f", "json"]))
        requests = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
                "protocolVersion": "2025-06-18", "clientInfo": {"name": "package-check", "version": "1"}, "capabilities": {}}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "describe_image", "arguments": {
                "source": str(file), "modules": ["stats"], "format": "json"}}},
        ]
        replies = [json.loads(line) for line in run("blindsight-mcp", stdin="".join(json.dumps(q) + "\n" for q in requests)).splitlines()]
        require([r.get("id") for r in replies] == [1, 2], "Unexpected MCP replies.")
        require(replies[0]["result"]["serverInfo"]["version"] == version, "MCP version mismatch.")
        mcp = replies[1]["result"]
        require(not mcp["isError"] and api == cli == mcp["structuredContent"], "Entrypoints disagree.")
        sample = api["modules"]["stats"]["data"]["channels"]
        require((api["width"], api["height"]) == (12, 8)
                and [sample[c]["mean"] for c in "rgb"] == [100, 120, 140], "Synthetic pixel oracle failed.")
        box = (.25, .25, .75, .75)
        local = blindsight.extract(str(file), modules=["stats"], crop=box).to_json()
        crop_cli = json.loads(run("blindsight", [str(file), "--crop", *map(str, box),
                                               "-m", "stats", "-f", "json"]))
        request = requests[-1]
        requests[-1] = {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {
            "name": "inspect_region", "arguments": {
                "source": str(file), "modules": ["stats"], "format": "json",
                **dict(zip(("x0", "y0", "x1", "y1"), box))}}}
        crop_reply = json.loads(run("blindsight-mcp", stdin="".join(json.dumps(q) + "\n" for q in requests)).splitlines()[-1])["result"]
        require(not crop_reply["isError"] and local == crop_cli == crop_reply["structuredContent"],
                "Installed crop entrypoints disagree.")
        require((local["width"], local["height"]) == (6, 4)
                and local["region"]["box_pixels"] == [3, 2, 9, 6], "Installed crop geometry differs.")
        color = "#64788c"
        color_api = blindsight.measure_color_regions(file, color, crop=box)
        color_cli = json.loads(run("blindsight", [str(file), "--measure-color", color,
                                        "--crop", *map(str, box), "-f", "json"]))
        requests[-1] = {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {
            "name": "measure_color_regions", "arguments": {
                "source": str(file), "color": color, "crop": box, "format": "json"}}}
        color_reply = json.loads(run("blindsight-mcp", stdin="".join(json.dumps(q) + "\n" for q in requests)).splitlines()[-1])["result"]
        require(not color_reply["isError"] and color_api == color_cli == color_reply["structuredContent"],
                "Installed native color crop entrypoints disagree.")
        require(color_api["matched_pixels"] == 24 and color_api["image_size"] == [6, 4]
                and color_api["region"]["box_pixels"] == [3, 2, 9, 6],
                "Installed native color crop geometry differs.")
        queries = [{"color": color, "crop": box}, {"color": "#ffffff"}]
        batch_api = blindsight.measure_color_regions_batch(file, queries)
        batch_cli = json.loads(run("blindsight", [str(file), "--measure-colors", json.dumps(queries),
                                                   "-f", "json"]))
        requests[-1] = {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {
            "name": "measure_color_regions_batch", "arguments": {
                "source": str(file), "queries": queries, "format": "json"}}}
        batch_reply = json.loads(run("blindsight-mcp", stdin="".join(json.dumps(q) + "\n" for q in requests)).splitlines()[-1])["result"]
        require(not batch_reply["isError"] and batch_api == batch_cli == batch_reply["structuredContent"],
                "Installed native color batch entrypoints disagree.")
        require(batch_api == {"results": [color_api, blindsight.measure_color_regions(file, "#ffffff")]},
                "Installed batch result differs from individual queries.")
        run_query = {"color": color, "axis": "columns", "positions": [0, 11, 0], "span": [1, 7]}
        run_api = blindsight.measure_color_runs(file, **run_query)
        run_cli = json.loads(run("blindsight", [str(file), "--measure-color-runs", json.dumps(run_query), "-f", "json"]))
        requests[-1] = {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {
            "name": "measure_color_runs", "arguments": {"source": str(file), **run_query, "format": "json"}}}
        run_reply = json.loads(run("blindsight-mcp", stdin="".join(json.dumps(q) + "\n" for q in requests)).splitlines()[-1])["result"]
        require(not run_reply["isError"] and run_api == run_cli == run_reply["structuredContent"],
                "Installed native color run entrypoints disagree.")
        require(run_api["strips"] == [
            {"index": x, "matched_pixels": 6, "run_count": 1, "runs_complete": True, "runs": [[1, 7]]}
            for x in [0, 11, 0]], "Installed scanline geometry differs.")
        seed_query = {"color": color, "points": [[11,7],[0,0],[11,7]]}
        seed_api = blindsight.measure_color_connectivity(file, **seed_query)
        seed_cli = json.loads(run("blindsight", [str(file), "--measure-color-connectivity", json.dumps(seed_query), "-f", "json"]))
        requests[-1] = {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {
            "name": "measure_color_connectivity", "arguments": {"source": str(file), **seed_query, "format": "json"}}}
        seed_reply = json.loads(run("blindsight-mcp", stdin="".join(json.dumps(q) + "\n" for q in requests)).splitlines()[-1])["result"]
        require(not seed_reply["isError"] and seed_api == seed_cli == seed_reply["structuredContent"],
                "Installed native color connectivity entrypoints disagree.")
        require(seed_api["groups"] == [{"group": 1, "matched_pixels": 96, "box_pixels": [0,0,12,8]}]
                and [seed["group"] for seed in seed_api["seeds"]] == [1,1,1], "Installed seed geometry differs.")
        palette_api = blindsight.measure_color_palette(file, limit=1, crop=box)
        palette_cli = json.loads(run("blindsight", [str(file), "--measure-color-palette", "--palette-limit", "1",
                                                      "--crop", *map(str,box), "-f", "json"]))
        requests[-1] = {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {
            "name": "measure_color_palette", "arguments": {"source": str(file), "limit": 1, "crop": box, "format": "json"}}}
        palette_reply = json.loads(run("blindsight-mcp", stdin="".join(json.dumps(q) + "\n" for q in requests)).splitlines()[-1])["result"]
        require(not palette_reply["isError"] and palette_api == palette_cli == palette_reply["structuredContent"],
                "Installed exact palette entrypoints disagree.")
        require(palette_api["colors"] == [{"color": color, "pixels": 24}]
                and palette_api["distinct_colors"] == 1 and palette_api["omitted_pixels"] == 0
                and palette_api["region"]["box_pixels"] == [3,2,9,6], "Installed palette oracle differs.")
        text_api = blindsight.locate_text(file, "known words")
        text_cli = json.loads(run("blindsight", [str(file), "--locate-text", "known words", "-f", "json"]))
        requests[-1] = {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {
            "name": "locate_text", "arguments": {"source": str(file), "query": "known words", "format": "json"}}}
        text_reply = json.loads(run("blindsight-mcp", stdin="".join(json.dumps(q) + "\n" for q in requests)).splitlines()[-1])["result"]
        require(not text_reply["isError"] and text_api == text_cli == text_reply["structuredContent"],
                "Installed unavailable OCR query entrypoints disagree.")
        require(text_api["status"] == "ocr_unavailable" and "observed_match_count" not in text_api,
                "Missing OCR must not report absence.")
        def qualified_hint(text, extra):
            # The distribution name on PyPI belongs to an unrelated project.
            # Check the user's installation guidance, not just unavailability.
            wording = " ".join(text.split()).lower()
            require(f"{extra} extra from this project's checkout or a trusted local wheel" in wording
                    and "blindsight[" not in wording, f"Unqualified {extra} installation hint: {text}")
        qualified_hint(text_api["reason"], "ocr")
        require("system Tesseract" in text_api["reason"], "Missing the separate Tesseract requirement.")
        queries = ["known words", "missing words"]
        batch_api = blindsight.locate_text_batch(file, queries)
        batch_cli = json.loads(run("blindsight", [str(file), "--locate-texts", json.dumps(queries), "-f", "json"]))
        requests[-1] = {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {
            "name": "locate_text_batch", "arguments": {"source": str(file), "queries": queries, "format": "json"}}}
        batch_reply = json.loads(run("blindsight-mcp", stdin="".join(json.dumps(q) + "\n" for q in requests)).splitlines()[-1])["result"]
        require(not batch_reply["isError"] and batch_api == batch_cli == batch_reply["structuredContent"],
                "Installed unavailable OCR batch entrypoints disagree.")
        for result in batch_api["results"]:
            require(result["status"] == "ocr_unavailable" and "observed_match_count" not in result,
                    "Missing OCR batch must not report absence.")
            qualified_hint(result["reason"], "ocr")
        changed = file.parent / "changed.png"
        with Image.open(file) as original:
            original.putpixel((3, 2), (100, 120, 141))
            original.save(changed)
        exact_api = blindsight.compare_pixel_changes(file, changed, crop=box)
        exact_cli = json.loads(run("blindsight", [str(file), "--compare-pixels-to", str(changed),
                                                   "--crop", *map(str, box), "-f", "json"]))
        requests[-1] = {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {
            "name": "compare_pixel_changes", "arguments": {"first": str(file), "second": str(changed),
                                                               "crop": box, "format": "json"}}}
        exact_reply = json.loads(run("blindsight-mcp", stdin="".join(json.dumps(q) + "\n" for q in requests)).splitlines()[-1])["result"]
        require(not exact_reply["isError"] and exact_api == exact_cli == exact_reply["structuredContent"],
                "Installed exact pixel-change entrypoints disagree.")
        require(exact_api["changed_pixels"] == 1 and exact_api["region"]["box_pixels"] == [3, 2, 9, 6]
                and exact_api["regions"][0]["box_pixels"] == [0, 0, 1, 1], "Installed pixel-change geometry differs.")
        gray = directory / "gray16.png"
        changed_gray = directory / "changed-gray16.png"
        image = Image.new("I;16", (4, 3), 32768)
        image.save(gray)
        image.putpixel((1, 1), 32769)
        image.save(changed_gray)
        gray_api = blindsight.compare_pixel_changes(gray, changed_gray, sample_mode="gray16")
        gray_cli = json.loads(run("blindsight", [str(gray), "--compare-pixels-to", str(changed_gray),
                                    "--pixel-sample-mode", "gray16", "-f", "json"]))
        requests[-1] = {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {
            "name": "compare_pixel_changes", "arguments": {"first": str(gray), "second": str(changed_gray),
                                                               "sample_mode": "gray16", "format": "json"}}}
        gray_reply = json.loads(run("blindsight-mcp", stdin="".join(json.dumps(q) + "\n" for q in requests)).splitlines()[-1])["result"]
        require(not gray_reply["isError"] and gray_api == gray_cli == gray_reply["structuredContent"],
                "Installed grayscale sample-change entrypoints disagree.")
        require(gray_api["changed_pixels"] == 1 and gray_api["color_space"] == "decoded-gray16"
                and gray_api["regions"][0]["box_pixels"] == [1, 1, 2, 2],
                "Installed unsigned grayscale sample geometry differs.")
        require(blindsight.compare_pixel_changes(gray, changed_gray)["status"] == "abstain",
                "Default RGB8 comparison accepted high depth.")
        requests[-1] = request
        # These are two different states: the image has measurable pixels;
        # OCR and ZXing were not run because their optional readers are absent.
        readers = ["stats", "ocr", "codes"]
        api_missing = blindsight.extract(str(file), modules=readers, codes_backend="zxing").to_json()
        cli_missing = json.loads(run("blindsight", [str(file), "-m", ",".join(readers), "--codes-backend", "zxing", "-f", "json"]))
        requests[-1]["params"]["arguments"].update(modules=readers, codes_backend="zxing")
        another = run("blindsight-mcp", stdin="".join(json.dumps(q) + "\n" for q in requests))
        mcp_missing = json.loads(another.splitlines()[-1])["result"]
        require(not mcp_missing["isError"] and api_missing == cli_missing == mcp_missing["structuredContent"],
                "Optional-reader availability differs among public interfaces.")
        modules = api_missing["modules"]
        require(modules["stats"] == api["modules"]["stats"], "Missing optional readers changed the pixel result.")
        for key, hint in [("ocr", "pytesseract"), ("codes", "ZXing")]:
            result = modules[key]
            require(result["available"] is False and result["data"] == {} and hint in result["note"],
                    f"The missing {key} reader did not return an explicit availability notice.")
        qualified_hint(modules["codes"]["note"], "codes")
        qualified_hint(run("blindsight", ["--help"]), "codes")

        requests[-1] = {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}
        listed = json.loads(run("blindsight-mcp", stdin="".join(json.dumps(q) + "\n" for q in requests)).splitlines()[-1])["result"]
        for name in ("describe_image", "inspect_region"):
            tool = next(t for t in listed["tools"] if t["name"] == name)
            qualified_hint(tool["inputSchema"]["properties"]["codes_backend"]["description"], "codes")
        requests[-1] = {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {
            "name": "capabilities", "arguments": {}}}
        cap = json.loads(run("blindsight-mcp", stdin="".join(json.dumps(q) + "\n" for q in requests)).splitlines()[-1])["result"]
        require(not cap["isError"], "Installed capabilities failed.")
        qualified_hint(cap["content"][0]["text"], "ocr")
        qualified_hint(cap["content"][0]["text"], "codes")
        require("UNAVAILABLE" in next(row for row in cap["content"][0]["text"].splitlines()
                                      if row.strip().startswith("ocr ")),
                "Missing reader must remain unavailable in capabilities.")

        crop_missing = blindsight.extract(str(file), modules=readers, codes_backend="zxing", crop=box).to_json()
        crop_missing_cli = json.loads(run("blindsight", [str(file), "-m", ",".join(readers),
                                                        "--codes-backend", "zxing", "--crop",
                                                        *map(str, box), "-f", "json"]))
        requests[-1] = {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {
            "name": "inspect_region", "arguments": {"source": str(file), "modules": readers,
                "codes_backend": "zxing", "format": "json", **dict(zip(("x0","y0","x1","y1"), box))}}}
        crop_missing_reply = json.loads(run("blindsight-mcp", stdin="".join(json.dumps(q) + "\n" for q in requests)).splitlines()[-1])["result"]
        require(not crop_missing_reply["isError"] and crop_missing == crop_missing_cli == crop_missing_reply["structuredContent"],
                "Installed optional-reader crop entrypoints disagree.")
        require(crop_missing["modules"]["stats"] == local["modules"]["stats"],
                "Missing optional readers changed cropped pixel evidence.")
        qualified_hint(crop_missing["modules"]["codes"]["note"], "codes")
    print(f"Blindsight {version}: {len(payload)} package files; wheel, sdist, Python, CLI and MCP checks passed.")


if __name__ == "__main__":
    main()
