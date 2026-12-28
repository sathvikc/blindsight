"""Measure six generated scans with an installed wheel. No downloads."""
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

from PIL import Image

root = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(root))
fixtures = runpy.run_path(str(root / "tests/test_tiff_mixed_page_contract.py"))


def run(cli, mcp):
    rows = []
    with tempfile.TemporaryDirectory() as directory:
        for mode, compression, flag, sample, expected in fixtures["CASES"]:
            path = Path(directory) / "scan.tif"
            fixtures["write_scan"](path, mode, compression, flag, sample)
            with Image.open(path) as scan:
                scan.seek(1)
                assert scan.mode == mode and scan.getpixel((4, 4)) == sample
            # ImageMagick does not use Pillow's multi-directory interface.
            dimensions = subprocess.check_output(
                ["magick", str(path) + "[1]", "-format", "%wx%h", "info:"], text=True,
            )
            assert dimensions == "18x13"
            proc = subprocess.run(
                [cli, str(path), "-m", "stats", "-f", "json", "--page-index", "1"],
                text=True, capture_output=True, timeout=20,
            )
            params = {"name": "describe_image", "arguments": {
                "source": str(path), "modules": ["stats"], "page_index": 1, "format": "json",
            }}
            request = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": params}
            reply = json.loads(subprocess.run(
                [mcp], input=json.dumps(request) + "\n", text=True, capture_output=True,
                check=True, timeout=20,
            ).stdout)["result"]
            if isinstance(expected, str):
                assert proc.returncode == 1 and not proc.stdout and expected in proc.stderr
                assert reply["isError"] and expected in reply["content"][0]["text"]
                assert "structuredContent" not in reply
            else:
                assert proc.returncode == 0 and not reply["isError"]
                descriptor = json.loads(proc.stdout)
                assert json.loads(reply["content"][0]["text"]) == descriptor
                assert fixtures["rgb_means"](descriptor) == expected
            rows.append({
                "mode": mode, "compression": compression, "subfile_type": flag,
                "imagemagick_selected_dimensions": dimensions,
                "pillow_source_pixel": sample, "cli_exit_code": proc.returncode,
                "cli_and_mcp_result": expected,
            })
    return rows


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]), indent=2))
