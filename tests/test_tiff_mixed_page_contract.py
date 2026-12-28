"""A readable first page must not masquerade as an unsupported second page."""
import hashlib
import json
import subprocess
import sys

import pytest
from PIL import Image, TiffImagePlugin

from blindsight import extract


# Start every scan with the same blue-tinted RGB page. Encode each later page
# normally, without editing its bytes or making the decoder report bad data.
CASES = [
    # mode, compression, subfile tag, source pixel, expected RGB or refusal
    ("RGBA", "raw", None, (100, 50, 40, 128), [177, 152, 147]),
    ("L", "raw", 2, 120, [120, 120, 120]),
    ("1", "group3", None, 255, "unsupported TIFF page compression"),
    ("LA", "raw", None, (136, 128), "unsupported TIFF samples per pixel"),
    ("F", "raw", None, 0.25, "unsupported TIFF sample layout"),
    ("L", "raw", 1, 120, "unsupported TIFF page layout or orientation"),
]


def write_scan(path, mode, compression, subfile, sample):
    with TiffImagePlugin.AppendingTiffWriter(str(path), new=True) as writer:
        with Image.new("RGB", (11, 9), (4, 14, 24)) as first:
            first.save(writer, format="TIFF", compression="raw")
        writer.newFrame()
        with Image.new(mode, (18, 13), sample) as second:
            tags = {} if subfile is None else {254: subfile}
            second.save(writer, format="TIFF", compression=compression, tiffinfo=tags)


def rgb_means(result):
    channels = result["modules"]["stats"]["data"]["channels"]
    return [channels[c]["mean"] for c in "rgb"]


@pytest.mark.parametrize(
    "mode,compression,subfile,sample,expected",
    CASES,
    ids=["alpha-on-white", "document-page", "group3-fax", "gray-alpha",
         "float-samples", "reduced-resolution-image"],
)
def test_measure_only_requested_page(tmp_path, mode, compression, subfile, sample, expected):
    path = tmp_path / "scan.tif"
    write_scan(path, mode, compression, subfile, sample)
    digest = hashlib.sha256(path.read_bytes()).digest()

    with Image.open(path) as scan:
        assert scan.n_frames == 2
        scan.seek(1)
        assert scan.mode == mode and scan.size == (18, 13)
        assert scan.getpixel((4, 4)) == sample
        assert scan.tag_v2.get(254) == subfile

    first = extract(path, modules=["stats"], page_index=0).to_json()
    assert first["source_page"]["next_ifd_present"] is True
    assert rgb_means(first) == [4, 14, 24]

    cli = subprocess.run(
        [sys.executable, "-m", "blindsight", str(path), "--page-index", "1",
         "-m", "stats", "-f", "json"],
        capture_output=True, text=True, timeout=20,
    )
    request = {
        "jsonrpc": "2.0", "id": 1, "method": "tools/call",
        "params": {"name": "describe_image", "arguments": {
            "source": str(path), "modules": ["stats"], "page_index": 1,
            "format": "json",
        }},
    }
    mcp = subprocess.run(
        [sys.executable, "-m", "blindsight.mcp_server"],
        input=json.dumps(request) + "\n", capture_output=True, text=True,
        check=True, timeout=20,
    )
    reply = json.loads(mcp.stdout)["result"]
    if isinstance(expected, str):
        with pytest.raises(ValueError, match=expected):
            extract(path, modules=["stats"], page_index=1)
        assert cli.returncode == 1 and not cli.stdout and expected in cli.stderr
        assert reply["isError"] and "structuredContent" not in reply
        assert expected in reply["content"][0]["text"]
    else:
        selected = extract(path, modules=["stats"], page_index=1).to_json()
        assert cli.returncode == 0
        assert json.loads(cli.stdout) == selected
        assert not reply["isError"] and json.loads(reply["content"][0]["text"]) == selected
        assert selected["source_page"]["ifd_index"] == 1
        assert selected["source_page"]["next_ifd_present"] is False
        assert selected["modules"]["stats"]["data"]["resolution"] == "18x13"
        assert rgb_means(selected) == expected
    assert hashlib.sha256(path.read_bytes()).digest() == digest


def test_supported_page_after_unsupported_prefix_is_not_silently_measured(tmp_path):
    # The same RGB page succeeds on its own; after a Group 3 prefix its
    # verified directory scope cannot be established by the bounded adapter.
    scan = tmp_path / "fax-then-color.tif"
    plain = tmp_path / "color-only.tif"
    with Image.new("1", (11, 9), 255) as fax, Image.new("RGB", (18, 13), "red") as red:
        with TiffImagePlugin.AppendingTiffWriter(str(scan), new=True) as writer:
            fax.save(writer, format="TIFF", compression="group3")
            writer.newFrame()
            red.save(writer, format="TIFF", compression="raw")
        red.save(plain, compression="raw")
    with Image.open(scan) as pages:
        pages.seek(1)
        assert pages.size == (18, 13) and pages.getpixel((3, 4)) == (255, 0, 0)
    assert rgb_means(extract(plain, page_index=0, modules=["stats"]).to_json()) == [255, 0, 0]
    with pytest.raises(ValueError, match="unsupported TIFF page compression"):
        extract(scan, page_index=1, modules=["stats"])
