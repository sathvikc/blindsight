"""Actual installed MCP locate_image reply for an unsupported later frame."""
from pathlib import Path
import json,sys,tempfile,os
import blindsight
from exercise import prepare,session

with tempfile.TemporaryDirectory(prefix="pair-demo-") as tmp:
    path=Path(tmp);truth=prepare(path);os.chdir(path)
    assert truth["frames.gif"][0]["rgb_sha256"]!=truth["frames.gif"][1]["rgb_sha256"]
    _,[reply]=session([("locate_image",{"query":"frames.gif","reference":"gif-zero.png","frame_index":1,"format":"json"})],"2025-06-18")
    print("Blindsight "+blindsight.__version__)
    print("locate_image(frame_index=1)")
    print("isError: "+json.dumps(reply["isError"]))
    if reply["isError"]:
        print(reply["content"][0]["text"])
    else:
        payload=reply["structuredContent"]
        print("status: "+payload["status"])
        print("decoder_frame_index: "+str(payload["query_source_frame"]["decoder_frame_index"]))
