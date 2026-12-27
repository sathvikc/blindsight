"""Regression for the synthetic neutral-inline temporary-path disclosure."""
from __future__ import annotations

import base64
import io
import json
import tempfile
from pathlib import Path

import pytest
from PIL import Image

from blindsight import mcp_server


def run_tool(tool, args, version, strict, monkeypatch):
    monkeypatch.setattr(mcp_server, "_JSON_ONLY", strict)
    frames = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize",
         "params": {"protocolVersion": version, "capabilities": {},
                    "clientInfo": {"name": "synthetic", "version": "1"}}},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
         "params": {"name": tool, "arguments": args}},
        {"jsonrpc": "2.0", "id": 3, "method": "ping", "params": {}},
    ]
    stdin = io.StringIO("".join(json.dumps(f) + "\n" for f in frames))
    stdout = io.StringIO()
    mcp_server.serve(stdin=stdin, stdout=stdout)
    messages = [json.loads(line) for line in stdout.getvalue().splitlines()]
    assert messages[-1]["result"] == {}  # Server survives the decode failure.
    return messages[1]["result"]


@pytest.mark.parametrize("version,strict,fmt", [
    ("2025-06-18", False, "text"),
    ("2025-06-18", False, "json"),
    ("2025-06-18", True, "json"),
    ("2025-03-26", False, "json"),
    ("2024-11-05", False, "text"),
])
@pytest.mark.parametrize("tool", ["describe_image", "inspect_region", "read_text"])
@pytest.mark.parametrize("data_uri", [False, True])
def test_neutral_inline_decode_error_hides_generated_path(tmp_path, monkeypatch, version, strict, fmt, tool, data_uri):
    # The canary is not in the submitted image or source argument. A quoted
    # directory exercises decoder-repr filenames as well as ordinary paths.
    scratch = tmp_path / "TEMP_DIR_CANARY_'quote"
    scratch.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(scratch))
    payload = base64.b64encode(b"NOT AN IMAGE " * 9).decode()
    source = "data:image/png;base64," + payload if data_uri else payload
    args = {"source": source}
    if tool != "read_text":
        args.update(modules=["stats"], format=fmt)
    if tool == "inspect_region":
        args.update(x0=0, y0=0, x1=1, y1=1)
    result = run_tool(tool, args, version, strict, monkeypatch)
    assert result["isError"] and "structuredContent" not in result
    text = result["content"][0]["text"]
    assert text.startswith("error: could not process image: cannot identify image file ")
    assert "<temporary image>" in text
    assert "TEMP_DIR_CANARY" not in text and "blindsight-" not in text
    assert not list(scratch.iterdir())


def test_local_path_error_keeps_caller_supplied_filename(tmp_path, monkeypatch):
    p = tmp_path / "CALLER_PATH_CANARY.bin"
    p.write_bytes(b"not an image")
    r = run_tool("describe_image", {"source": str(p), "modules": ["stats"]},
                 "2025-06-18", False, monkeypatch)
    assert r["isError"]
    text = r["content"][0]["text"]
    assert repr(str(p)) in text and "<temporary image>" not in text


def test_generated_crop_error_hides_both_paths_and_cleans_up(tmp_path, monkeypatch):
    scratch = tmp_path / "TEMP_DIR_CANARY"
    scratch.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(scratch))
    image = io.BytesIO()
    Image.new("RGB", (20, 20), "white").save(image, "PNG")
    source = "data:image/png;base64," + base64.b64encode(image.getvalue()).decode()
    made = []
    real = tempfile.mkstemp
    def tracked(*args, **kwargs):
        fd, name = real(*args, **kwargs)
        made.append(name)
        return fd, name
    monkeypatch.setattr(tempfile, "mkstemp", tracked)
    # Controlled supplementary unit regression: fail only after the internally
    # generated crop has been allocated. Its underlying error includes both
    # exact generated files. This is not part of the frozen real decoder audit.
    def fail(path, *args, **kwargs):
        assert len(made) == 2 and path == made[1]
        raise ValueError(f"crop read failed {made[0]!r} then {made[1]!r}")
    monkeypatch.setattr(mcp_server, "extract_selected", fail)
    args = {"source": source, "x0": 0, "y0": 0, "x1": .5, "y1": .5, "modules": ["stats"], "format": "json"}
    r = run_tool("inspect_region", args, "2025-06-18", True, monkeypatch)
    assert r["isError"] and "structuredContent" not in r
    assert r["content"][0]["text"] == "error: could not process image: crop read failed '<temporary image>' then '<temporary image>'"
    assert not list(scratch.iterdir())


def test_only_exact_generated_paths_are_replaced():
    path = r"/tmp/TEMP_CANARY/a\b.img"
    error = ValueError(f"cannot read {path!r}; caller named /tmp/TEMP_CANARY/other.img")
    result = mcp_server._generated_path_error(error, [path])
    assert result is not None
    assert str(result) == "could not process image: cannot read '<temporary image>'; caller named /tmp/TEMP_CANARY/other.img"
    unchanged = ValueError("caller file name and URL query remain")
    assert mcp_server._generated_path_error(unchanged, [path]) is None


@pytest.mark.parametrize("path", [
    "/tmp/CANARY_'quoted\\dir/file.img",
    '/tmp/CANARY_"quoted\\dir/file.img',
    "/tmp/CANARY_'both\"\\dir/file.img",
    "/tmp/CANARY_\nnewline/file.img",
])
def test_single_string_keyerror_preserves_standard_repr(path):
    unrelated = "/user/keep-this.img"
    original = KeyError(f"read {path!r}; caller {unrelated!r}")
    expected = KeyError(f"read {'<temporary image>'!r}; caller {unrelated!r}")
    result = mcp_server._generated_path_error(original, [path])
    assert result is not None
    assert str(result) == f"missing required argument {expected}"
    assert mcp_server._generated_path_error(KeyError(f"read {unrelated!r}"), [path]) is None


@pytest.mark.parametrize("tool", ["describe_image", "inspect_region"])
def test_generated_keyerror_with_quoted_path_through_mcp(tmp_path, monkeypatch, tool):
    scratch = tmp_path / "TEMP_DIR_CANARY_'quote\\slash"
    scratch.mkdir(parents=True)
    monkeypatch.setattr(tempfile, "tempdir", str(scratch))
    image = io.BytesIO()
    Image.new("RGB", (20, 20), "white").save(image, "PNG")
    source = "data:image/png;base64," + base64.b64encode(image.getvalue()).decode()
    unrelated = "USER_PATH_CANARY/keep.png"

    def fail(path, *args, **kwargs):
        raise KeyError(f"read {path!r}; caller {unrelated!r}")

    monkeypatch.setattr(mcp_server, "extract_selected", fail)
    args = {"source": source, "modules": ["stats"], "format": "json"}
    if tool == "inspect_region":
        args.update(x0=0, y0=0, x1=.5, y1=.5)
    r = run_tool(tool, args, "2025-06-18", True, monkeypatch)
    assert r["isError"] and "structuredContent" not in r
    expected = KeyError(f"read {'<temporary image>'!r}; caller {unrelated!r}")
    assert r["content"][0]["text"] == f"error: missing required argument {expected}"
    assert not list(scratch.iterdir())
