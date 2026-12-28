"""One valid AVIF must either be read correctly or rejected without results."""
import json
from pathlib import Path
import subprocess
import sys

import pytest
from PIL import Image, UnidentifiedImageError
from blindsight import extract
from blindsight.mcp_server import handle_message


def test_installed_avif_reader_or_explicit_refusal():
    path = Path(__file__).parent / "fixtures/avif/colors-animated-8bpc.avif"
    Image.init()
    available = "AVIF" in Image.OPEN
    args = dict(source=str(path), modules=["stats"], format="json")
    call = dict(jsonrpc="2.0", id=1, method="tools/call",
                params=dict(name="describe_image", arguments=args))
    mcp = handle_message(call)["result"]
    cli = subprocess.run([sys.executable, "-m", "blindsight", str(path),
                          "-m", "stats", "-f", "json"], capture_output=True, text=True)
    if not available:
        with pytest.raises(UnidentifiedImageError, match="cannot identify image file"):
            extract(str(path), modules=["stats"])
        assert cli.returncode == 1 and not cli.stdout and "Traceback" not in cli.stderr
        assert "cannot identify image file" in cli.stderr
        assert mcp["isError"] and "structuredContent" not in mcp
        assert "cannot identify image file" in mcp["content"][0]["text"]
        return
    desc = extract(str(path), modules=["stats"]).to_json()
    assert desc["source_frame"]["decoder_frame_count"] == 5
    assert desc["source_frame"]["decoder_frame_index"] == 0
    assert cli.returncode == 0 and json.loads(cli.stdout) == desc
    assert not mcp["isError"] and json.loads(mcp["content"][0]["text"]) == desc
