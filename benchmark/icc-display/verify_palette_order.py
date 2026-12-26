"""Supplementary peer regression; never changes the frozen 52-case holdout."""
import hashlib
import importlib.util
import json
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

import blindsight
from blindsight.mcp_server import _extract_from_source
from PIL import __version__ as pillow_version
import zlib

HERE = Path(__file__).resolve().parent
target, controls, output = map(lambda p: Path(p).resolve(), sys.argv[1:4])
assert Path(blindsight.__file__).resolve().is_relative_to(target)
spec = importlib.util.spec_from_file_location("wire", HERE.parent / "region-retention/verify.py")
wire = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wire)
source = controls / "control-p3-palette.png"
raw = source.read_bytes()

def sha(data):
    return hashlib.sha256(data).hexdigest()

freeze = json.loads((HERE / "freeze.json").read_text())
case = next(c for c in freeze["cases"] if c["id"] == "control-p3-palette")
assert sha(raw) == case["sha256"]
chunks = []
i = 8
while i < len(raw):
    n, name = struct.unpack_from(">I4s", raw, i)
    data = raw[i:i + 12 + n]
    assert struct.unpack_from(">I", data, 8 + n)[0] == zlib.crc32(data[4:8 + n]) & 0xffffffff
    chunks.append((name, data))
    i += 12 + n
assert i == len(raw)
before = [name.decode() for name, _ in chunks]
profile = chunks.pop(next(j for j, c in enumerate(chunks) if c[0] == b"iCCP"))
chunks.insert(1 + next(j for j, c in enumerate(chunks) if c[0] == b"PLTE"), profile)
after = [name.decode() for name, _ in chunks]
bad = raw[:8] + b"".join(data for _, data in chunks)
assert before.index("iCCP") < before.index("PLTE") < before.index("IDAT")
assert after.index("PLTE") < after.index("iCCP") < after.index("IDAT")
assert sorted(before) == sorted(after)
with tempfile.TemporaryDirectory() as d:
    path = Path(d) / "palette.png"
    path.write_bytes(raw)
    modules = ["stats", "colors"]
    common = {"source": str(path), "modules": modules, "format": "json"}
    crop = (0, 0, .5, .5)
    coords = dict(zip(("x0", "y0", "x1", "y1"), crop))
    default_calls = [("describe_image", common), ("inspect_region", common | coords)]
    explicit_calls = [(name, args | {"color_mode": "icc-srgb"}) for name, args in default_calls]
    def overview(mode):
        return blindsight.extract(str(path), modules=modules, color_mode=mode).to_json()
    def region(mode):
        return _extract_from_source(str(path), modules=modules, crop=crop, color_mode=mode).to_json()
    decoded = [overview("decoded"), region("decoded")]
    assert all("color_view" in x for x in (overview("icc-srgb"), region("icc-srgb")))
    cli = [str(path), "-m", "stats,colors", "-f", "json"]
    before_cli = wire.call_cli(target, cli)
    assert "color_view" in json.loads(wire.call_cli(target, cli + ["--color-mode", "icc-srgb"]))
    before_wire = {}
    for strict in (False, True):
        _, replies, _ = wire.session(target, default_calls + explicit_calls, strict=strict)
        assert all(not r["isError"] for r in replies)
        before_wire[strict] = replies[:2]
    path.write_bytes(bad)
    assert [overview("decoded"), region("decoded")] == decoded
    assert wire.call_cli(target, cli) == before_cli
    for operation in (overview, region):
        try:
            operation("icc-srgb")
        except ValueError as e:
            assert "late or duplicate PNG iCCP" in str(e)
        else:
            raise AssertionError("late profile accepted")
    rejected = subprocess.run([str(target / "bin/blindsight"), *cli, "--color-mode", "icc-srgb"],
                              env=wire.env(target), capture_output=True, text=True)
    assert rejected.returncode and not rejected.stdout and "late or duplicate PNG iCCP" in rejected.stderr
    for strict in (False, True):
        _, replies, _ = wire.session(target, default_calls + explicit_calls, strict=strict)
        assert replies[:2] == before_wire[strict]
        for reply in replies[2:]:
            assert reply["isError"] and "structuredContent" not in reply
            assert "late or duplicate PNG iCCP" in reply["content"][0]["text"]
receipt = {"version": blindsight.__version__, "pillow": pillow_version,
           "source_sha256": sha(raw), "supplemental_invalid_sha256": sha(bad),
           "original_chunks": before, "invalid_chunks": after,
           "all_original_chunk_crcs_valid_and_unchanged": True,
           "valid_python_overview_crop_accepted": 2, "invalid_python_overview_crop_refused": 2,
           "valid_cli_accepted": 1, "invalid_cli_refused": 1,
           "valid_mcp_overview_crop_accepted": 4, "invalid_mcp_overview_crop_refused": 4,
           "decoded_python_cli_mcp_before_after_exact": True}
output.write_text(json.dumps(receipt, indent=2) + "\n")
print(output.read_text())
