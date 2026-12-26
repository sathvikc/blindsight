"""Compare archived installed results and measure serialization overhead only."""
from __future__ import annotations

import argparse
import gzip
import json
from pathlib import Path
import statistics
import time
import tracemalloc


def serialize(data, native):
    text = json.dumps(data, indent=2, allow_nan=False)
    result = {"content": [{"type": "text", "text": text}], "isError": False}
    if native:
        result["structuredContent"] = data
    return json.dumps({"jsonrpc":"2.0","id":3,"result":result}, ensure_ascii=True)


def cost(data, native):
    timings = []
    for _ in range(7):
        start = time.perf_counter()
        for _ in range(50):
            serialize(data, native)
        timings.append((time.perf_counter()-start)/50*1000)
    tracemalloc.start()
    serialize(data, native)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return {"median_ms":statistics.median(timings), "peak_python_bytes":peak}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("baseline", type=Path)
    p.add_argument("candidate", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    old = json.loads(args.baseline.read_text())
    new = json.loads(args.candidate.read_text())
    assert old["inputs"] == new["inputs"] and old["cases"].keys() == new["cases"].keys()
    assert old["version"] == "0.24.1" and new["version"] == "0.25.0"
    assert new["official_sdk_validated"] == len(new["cases"])
    frozen = {}
    for name, case in old["cases"].items():
        candidate = new["cases"][name]
        for mode in ("modern-json","modern-text","legacy-json","legacy2-json"):
            assert case[mode]["text_sha256"] == candidate[mode]["text_sha256"], (name, mode)
            assert case[mode].get("data") == candidate[mode].get("data"), (name, mode, "data")
            if mode != "modern-json":
                assert case[mode]["bytes"] == candidate[mode]["bytes"], (name, mode, "wire size")
        assert case["modern-json"]["data"] == candidate["strict-json"]["data"]
        assert case["modern-json"]["text_sha256"] == candidate["strict-json"]["text_sha256"]
        assert case.get("python_cli_parity") == candidate.get("python_cli_parity")
        frozen[name] = {
            "data":case["modern-json"]["data"], "old_text_sha256":case["modern-text"]["text_sha256"],
            "json_text_sha256":case["modern-json"]["text_sha256"],
            "legacy_wire_bytes":case["modern-json"]["bytes"],
            "native_wire_bytes":candidate["modern-json"]["bytes"],
            "python_cli_parity":case.get("python_cli_parity", False),
        }
    # File labels only; exact source paths are machine-specific and never
    # an extra field on the runtime response. Keep hashes of original text.
    aliases = {path:Path(path).name for path in old["inputs"]}
    def canonical(value):
        if isinstance(value, dict):
            return {k:canonical(v) for k,v in value.items()}
        if isinstance(value, list):
            return [canonical(v) for v in value]
        if isinstance(value, str):
            for path, label in aliases.items():
                if value == path or value.startswith(path+" [region "):
                    return label + value[len(path):]
        return value
    largest = max(frozen, key=lambda name:frozen[name]["native_wire_bytes"])
    data = frozen[largest]["data"]
    metrics = {
        "cases":len(frozen), "python_cli_parity":sum(c["python_cli_parity"] for c in frozen.values()),
        "official_sdk_validated":new["official_sdk_validated"],
        "baseline_sessions":old["sessions"], "candidate_sessions":new["sessions"],
        "baseline_peak_child_rss_kib":old["peak_child_rss_kib"],
        "candidate_peak_child_rss_kib":new["peak_child_rss_kib"],
        "serialization_case":largest, "serialization_legacy":cost(data,False),
        "serialization_native":cost(data,True),
        "input_sha256":{aliases[k]:v for k,v in old["inputs"].items()},
        "statuses":{name:case["data"].get("status") for name,case in frozen.items()},
    }
    args.out.mkdir(exist_ok=True)
    (args.out/"verification.json").write_text(json.dumps(metrics, indent=2)+"\n")
    (args.out/"frozen-results.json.gz").write_bytes(gzip.compress(
        json.dumps(canonical(frozen), ensure_ascii=True, indent=2).encode(), mtime=0))
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
