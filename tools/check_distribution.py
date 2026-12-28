"""Check built archives; compare installed Python, CLI and MCP on one known raster."""
from __future__ import annotations

import json
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from importlib import metadata
from pathlib import Path, PurePosixPath

from PIL import Image

import blindsight


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def main():
    dist = Path(sys.argv[1]).resolve()
    (wheel,) = dist.glob("*.whl")
    (sdist,) = dist.glob("*.tar.gz")
    repo = Path(__file__).resolve().parents[1]
    require(not Path(blindsight.__file__).resolve().is_relative_to(repo),
            "Expected an installed wheel, not the source checkout.")
    version = metadata.version("blindsight")
    require(blindsight.__version__ == version, "Installed runtime and metadata versions differ.")
    source_files = {p.relative_to(repo).as_posix() for p in (repo / "blindsight").rglob("*.py")}
    with zipfile.ZipFile(wheel) as archive:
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
        require(all(p.parts[0] == root for p in names), "Unexpected sdist root.")
        require(all(not (len(p.parts) > 1 and p.parts[1] in {"evidence", "benchmark", "examples", ".github", "graphify-out"}) for p in names),
                "Internal evidence or checkout-only files entered the sdist.")
        require(all(PurePosixPath(root, p) in names for p in payload), "sdist misses shipped Python files.")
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
    print(f"Blindsight {version}: {len(payload)} package files; wheel, sdist, Python, CLI and MCP checks passed.")


if __name__ == "__main__":
    main()
