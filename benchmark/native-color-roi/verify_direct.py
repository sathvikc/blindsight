"""Replay frozen ROI evidence on separately installed before/after packages."""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

import jsonschema
from PIL import Image


def run(package, module, args=(), stdin=None, *, strict=False):
    env = {**os.environ, "PYTHONPATH": str(package),
           "BLINDSIGHT_MCP_JSON_ONLY": "1" if strict else "0"}
    return subprocess.run([sys.executable, *module, *args], env=env, text=True,
                          input=stdin, capture_output=True, check=True, timeout=90).stdout


def api(package, args):
    script = ("import json,sys; from blindsight import measure_color_regions; "
              "print(json.dumps([measure_color_regions(**a) for a in json.load(sys.stdin)]))")
    return json.loads(run(package, ["-c", script], stdin=json.dumps(args)))


def mcp(package, args, protocol, *, strict=False):
    requests = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion": protocol, "capabilities": {},
            "clientInfo": {"name": "frozen ROI replay", "version": "1"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
    ]
    requests += [{"jsonrpc": "2.0", "id": i+3, "method": "tools/call", "params": {
        "name": "measure_color_regions", "arguments": {**a, "format": "json"}}}
        for i,a in enumerate(args)]
    raw = run(package, ["-m", "blindsight.mcp_server"],
              stdin="".join(json.dumps(r)+"\n" for r in requests), strict=strict)
    responses = [json.loads(line)["result"] for line in raw.splitlines()]
    schema = next(t for t in responses[1]["tools"] if t["name"]=="measure_color_regions")
    output = []
    for reply in responses[2:]:
        assert not reply["isError"], reply
        data = json.loads(reply["content"][0]["text"])
        if protocol == "2025-06-18":
            assert data == reply["structuredContent"]
        if strict:
            jsonschema.validate(data, schema["outputSchema"])
        output.append(data)
    return output


def cli(package, args):
    command = [args["source"], "--measure-color", args["color"], "-f", "json"]
    for key in ("tolerance", "min_pixels"):
        if key in args:
            command += ["--color-"+key.replace("_", "-"), str(args[key])]
    if "crop" in args:
        command += ["--crop", *map(str,args["crop"])]
    return json.loads(run(package, ["-m", "blindsight"], command))


def main():
    parser = argparse.ArgumentParser()
    for arg in ("work","repo","before","after","out"):
        parser.add_argument(arg,type=Path)
    config = parser.parse_args()
    repo = config.repo.resolve()
    before, after, out = config.before.resolve(), config.after.resolve(), config.out.resolve()
    rows = [*json.loads((repo/"benchmark/native-color-roi/real.json").read_text()),
            *json.loads((repo/"benchmark/native-color-roi/controls.json").read_text())]
    os.chdir(config.work)
    full_args, roi_args, expected, labels = [], [], [], []
    for row in rows:
        name = row["case"]
        if "roi" in row:
            source = row["source"]
            if source.startswith("repository:"):
                source = str(repo/source.removeprefix("repository:"))
            color = row["color"]
            box = row["box"]
            with Image.open(source) as image:
                w,h = image.size
            full = dict(source=source,color=color,tolerance=row.get("tolerance",0),min_pixels=row.get("min_pixels",1))
            crop = [box[0]/w,box[1]/h,box[2]/w,box[3]/h]
            want = {**row["roi"],"coordinate_frame":"crop-local-decoded-image-pixel-edges",
                    "region":{"original_width":w,"original_height":h,"box_pixels":box}}
        else:
            source = {"area-cap":"area-cap.png","side-cap":"side-cap.png",
                      "bytes-cap":"bytes-cap.png","TIFF":"unsupported.tiff",
                      "animation":"animated.gif"}[name]
            full = dict(source=source,color="#ff0000")
            crop = [0,0,.001,1]
            want = None
        full_args.append(full);roi_args.append({**full,"crop":crop})
        expected.append(want);labels.append(name)
    baseline, current = api(before,full_args), api(after,full_args)
    assert baseline == current
    direct = api(after,roi_args)
    legacy = mcp(after,roi_args,"2024-11-05")
    structured = mcp(after,roi_args,"2025-06-18")
    strict = mcp(after,roi_args,"2025-06-18",strict=True)
    assert direct == legacy == structured == strict
    assert mcp(before,full_args,"2025-06-18") == mcp(after,full_args,"2025-06-18") == baseline
    proof=[]
    for i,name in enumerate(labels):
        actual=direct[i]
        assert actual == (expected[i] if expected[i] is not None else baseline[i]), name
        assert cli(after,roi_args[i]) == actual, name
        assert cli(after,full_args[i]) == cli(before,full_args[i]) == baseline[i], name
        proof.append(dict(case=name,default_unchanged=True,all_entrypoints_equal=True,
                          frozen_manual_or_abstention_equal=True,result=actual))
        print(name,actual["status"],actual["matched_pixels"],flush=True)
    out.write_text(json.dumps(proof,indent=2)+"\n")


if __name__=="__main__":
    main()
