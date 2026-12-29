import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

from blindsight import compare_images, extract


def hash_json(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def record_exception(exc):
    return {"type": type(exc).__name__, "reason": getattr(exc, "reason", None),
            "native_retry": getattr(exc, "native_retry", None), "message": str(exc)}


def run():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    records = []
    variants = ["early", "legacy-late", "no-exif", "early-duplicate", "early-same",
                "late-duplicate", "late-same", "between-idat", "bad-crc-early",
                "bad-crc-late", "text-overrides-early", "text-overrides-late", "text-not-exif"]
    requests = [dict(jsonrpc="2.0",id=1,method="initialize",params=dict(protocolVersion="2025-06-18",capabilities={},clientInfo=dict(name="orientation-recovery",version="1")))]
    for variant in variants:
        source = str(Path(variant) / "source.png")
        row = {"variant": variant, "source_sha256": hashlib.sha256(Path(source).read_bytes()).hexdigest(), "results": {}}
        for frame in ("display", "native"):
            for crop in (False, True):
                key = frame + ("-crop" if crop else "-full")
                box = (0, 0, .5, .5)
                opts = dict(modules=["stats", "colors"], coordinate_frame=frame)
                try:
                    d = extract(source, **opts, **({"crop": box} if crop else {})).to_json()
                    py = {"payload_sha256": hash_json(d), "size": [d["width"], d["height"]]}
                except Exception as exc:
                    py = record_exception(exc)
                argv = [sys.executable, "-m", "blindsight", source, "-m", "stats,colors", "-f", "json", "--coordinate-frame", frame]
                if crop:
                    argv += ["--crop", *map(str, box)]
                cli = subprocess.run(argv, capture_output=True, text=True)
                cl = {"exit": cli.returncode, "stderr": cli.stderr.strip(), "stdout_empty": not bool(cli.stdout)}
                if cli.returncode == 0:
                    cl["payload_sha256"] = hash_json(json.loads(cli.stdout))
                    assert cl["payload_sha256"] == py["payload_sha256"]
                req = dict(source=source, format="json", **opts)
                if crop:
                    req.update(dict(zip(("x0", "y0", "x1", "y1"), box)))
                request_id = len(requests) + 1
                requests.append(dict(jsonrpc="2.0", id=request_id, method="tools/call",
                                     params=dict(name="inspect_region" if crop else "describe_image", arguments=req)))
                row["results"][key] = dict(python=py, cli=cl, mcp_id=request_id)
        try:
            row["pairwise"] = {"payload_sha256": hash_json(compare_images(source, source))}
        except Exception as exc:
            row["pairwise"] = record_exception(exc)
        records.append(row)
        print(variant, flush=True)
    mcp = subprocess.run([sys.executable, "-m", "blindsight.mcp_server"],
                         input="".join(json.dumps(q)+"\n" for q in requests),
                         text=True, capture_output=True, check=True)
    replies = {r["id"]:r["result"] for r in map(json.loads, mcp.stdout.splitlines()) if "result" in r}
    for row in records:
        for key,result in row["results"].items():
            reply = replies[result.pop("mcp_id")]
            if reply["isError"]:
                result["mcp"] = {"isError": True, "text": reply["content"][0]["text"], "structured": "structuredContent" in reply}
            else:
                payload = reply["structuredContent"]
                assert json.loads(reply["content"][0]["text"]) == payload
                result["mcp"] = {"isError": False, "payload_sha256": hash_json(payload)}
                assert result["mcp"]["payload_sha256"] == result["python"]["payload_sha256"]
    args.output.write_text(json.dumps(records, indent=2)+"\n")


if __name__ == "__main__":
    run()
