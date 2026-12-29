"""Use the unchanged frozen scorer, with only the existing 2000-word opt-in."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys


def hashes(data):
    return dict(
        text_sha256=hashlib.sha256(data["text"].encode()).hexdigest(),
        line_boxes_sha256=hashlib.sha256(json.dumps(data["line_boxes"],sort_keys=True).encode()).hexdigest(),
    )


def expanded(root, output):
    from blindsight import context
    from blindsight.modules import ocr

    probe=Path(__file__).resolve().parents[1]/"probe.py"
    spec=importlib.util.spec_from_file_location("frozen_probe",probe)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    original_load=context.load_context
    original_run=ocr.run
    meta=[]

    def load(*args,**kwargs):
        ctx=original_load(*args,**kwargs)
        ctx.ocr_word_limit=2000  # same context setting as extract(..., ocr_word_limit=2000)
        return ctx

    def run(ctx):
        data=original_run(ctx)
        meta.append(dict(image=Path(ctx.path).name,word_count=data.get("word_count"),
                         word_boxes_count=data.get("word_boxes_count"),
                         word_boxes_truncated=data.get("word_boxes_truncated"),
                         confidence=data.get("confidence"),ocr_pass=data.get("pass"),**hashes(data)))
        return data

    try:
        context.load_context=load
        ocr.run=run
        module.run(json.loads(probe.with_name("manifest.json").read_text()),
                   root,output/"current-expanded.json")
    finally:
        context.load_context=original_load
        ocr.run=original_run
    (output/"current-expanded-metadata.json").write_text(json.dumps(meta,indent=2)+"\n")


def public_cap_control(root, output):
    from blindsight import extract
    import cv2
    cv2.setNumThreads(1)
    data=[]
    for limit in (80,2000):
        p="cotton-table.png"
        api=extract(p,modules=["ocr"],ocr_word_limit=limit).to_json()

        def call(args, stdin=None):
            return subprocess.run([sys.executable,*args],input=stdin,text=True,
                                  capture_output=True,check=True,timeout=90).stdout

        cli=json.loads(call(["-m","blindsight",p,"-m","ocr","--ocr-word-limit",str(limit),"-f","json"]))
        req=[{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18",
              "capabilities":{},"clientInfo":{"name":"archival-rerun","version":"1"}}},
             {"jsonrpc":"2.0","method":"notifications/initialized"},
             {"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"describe_image",
              "arguments":{"source":p,"modules":["ocr"],"ocr_word_limit":limit,"format":"json"}}}]
        reply=json.loads(call(["-m","blindsight.mcp_server"],"".join(json.dumps(x)+"\n" for x in req)).splitlines()[-1])["result"]
        assert not reply["isError"] and api==cli==reply["structuredContent"]==json.loads(reply["content"][0]["text"])
        data.append(api["modules"]["ocr"]["data"])
    a,b=data
    assert a["text"]==b["text"] and a["line_boxes"]==b["line_boxes"] and a["word_boxes"]==b["word_boxes"][:80]
    meta=[]
    for limit,result in zip((80,2000),data):
        meta.append(dict(limit=limit,word_count=result["word_count"],
                         word_boxes_count=result["word_boxes_count"],
                         word_boxes_truncated=result["word_boxes_truncated"],**hashes(result),
                         full_api_cli_mcp_equal=True))
    (output/"public-api-cap-control.json").write_text(json.dumps(meta,indent=2)+"\n")


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("root",type=Path)
    parser.add_argument("output",type=Path)
    a=parser.parse_args()
    root,output=a.root.resolve(),a.output.resolve()
    os.chdir(root)
    expanded(Path("."),output)
    public_cap_control(root,output)


if __name__=="__main__":
    main()
