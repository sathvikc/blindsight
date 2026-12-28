"""Malformed stdio frames must not invoke tools, renegotiate or poison replies."""
from __future__ import annotations

import io
import json
import os
import subprocess
import sys

import pytest
from PIL import Image

from blindsight import mcp_server


def request(id_=1, method="ping", **fields):
    return {"jsonrpc": "2.0", "id": id_, "method": method, **fields}


def frame(message):
    return (json.dumps(message, ensure_ascii=False) + "\n").encode()


def strict_replies(data):
    def reject_constant(value):
        pytest.fail(f"non-JSON number emitted on stdout: {value}")

    return [json.loads(line, parse_constant=reject_constant) for line in data.splitlines()]


def exchange(*messages):
    stdin = io.BytesIO(b"".join(frame(message) for message in messages))
    stdout = io.StringIO()
    assert mcp_server.serve(stdin, stdout) == 0
    return strict_replies(stdout.getvalue())


def error(reply, id_, code):
    assert reply["jsonrpc"] == "2.0"
    assert reply["id"] == id_
    assert reply["error"]["code"] == code
    assert "result" not in reply


@pytest.mark.parametrize("protocol", ["2025-06-18", "2025-03-26", "2024-11-05"])
def test_notifications_do_not_dispatch_or_change_negotiation(tmp_path, monkeypatch, protocol):
    path = tmp_path / "sample.png"
    Image.new("RGB", (24, 12), "red").save(path)

    def no_notification_io(*args, **kwargs):
        pytest.fail("one-way tools/call was dispatched")

    monkeypatch.setitem(mcp_server._TOOL_HANDLERS, "read_text", no_notification_io)
    alternative = "2024-11-05" if protocol == "2025-06-18" else "2025-06-18"
    args = {"name": "describe_image", "arguments": {
        "source": str(path), "modules": ["stats"], "format": "json"}}
    init, result, ping = exchange(
        request("init", "initialize", params={"protocolVersion": protocol}),
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "method": "ping"},
        {"jsonrpc": "2.0", "method": "initialize", "params": {"protocolVersion": alternative}},
        {"jsonrpc": "2.0", "method": "tools/list"},
        {"jsonrpc": "2.0", "method": "tools/call", "params": {"name": "read_text"}},
        {"jsonrpc": "2.0", "method": "unknown"},
        request(0, "tools/call", params=args),
        request("recovery"),
    )
    assert init["result"]["protocolVersion"] == protocol
    assert result["id"] == 0
    assert result["result"]["isError"] is False
    measured = json.loads(result["result"]["content"][0]["text"])
    assert measured["width"] == 24
    if protocol == "2025-06-18":
        assert result["result"]["structuredContent"] == measured
    else:
        assert "structuredContent" not in result["result"]
    assert ping == {"jsonrpc": "2.0", "id": "recovery", "result": {}}


@pytest.mark.parametrize("id_", [None, True, False, [], {}, 1.5])
def test_invalid_request_ids_are_not_echoed(id_):
    bad, good = exchange(request(id_), request("ok"))
    error(bad, None, -32600)
    assert good["id"] == "ok" and good["result"] == {}


@pytest.mark.parametrize("message", [None, "ping", {"id": 1},
    {"jsonrpc": "2.0", "id": 1}, request(1, []),
    {"jsonrpc": "1.0", "id": 1, "method": "ping"}])
def test_invalid_envelope_does_not_dispatch(message):
    bad, good = exchange(message, request("ok"))
    error(bad, None, -32600)
    assert good["id"] == "ok"


@pytest.mark.parametrize("params", [None, [], ["wrong"], False, 0, "", 42])
def test_malformed_params_do_not_succeed_or_change_session(params, tmp_path):
    path = tmp_path / "sample.png"
    Image.new("RGB", (12, 12), "red").save(path)
    _, bad_list, bad_init, good = exchange(
        request(1, "initialize", params={"protocolVersion": "2025-06-18"}),
        request(2, "tools/list", params=params),
        request(3, "initialize", params=params),
        request(4, "tools/call", params={"name": "describe_image", "arguments": {
            "source": str(path), "modules": ["stats"], "format": "json"}}),
    )
    error(bad_list, 2, -32602)
    error(bad_init, 3, -32602)
    assert "structuredContent" in good["result"]


@pytest.mark.parametrize("params", [{}, {"name": None}, {"name": []}, {"name": {}}])
def test_invalid_tool_name_is_invalid_params(params):
    bad, good = exchange(request(1, "tools/call", params=params), request(2))
    error(bad, 1, -32602)
    assert good["result"] == {}


def test_batch_retains_individual_responses_but_not_notifications():
    replies = exchange([], [
        {"jsonrpc": "2.0", "method": "ping"},
        request(1, "ping"), request(2, "notifications/initialized"), None,
        request(3, "tools/list", params=[]),
        request(4, "tools/call", params={"name": "unknown"}),
    ], request("after"))
    assert len(replies) == 7
    error(replies[0], None, -32600)
    assert replies[1] == {"jsonrpc": "2.0", "id": 1, "result": {}}
    error(replies[2], 2, -32601)
    error(replies[3], None, -32600)
    error(replies[4], 3, -32602)
    error(replies[5], 4, -32602)
    assert replies[6]["id"] == "after"


def invalid_frames():
    return [
        b'{"jsonrpc":"2.0","id":"bad\xff","method":"ping"}\n',
        b'{"jsonrpc":"2.0","id":NaN,"method":"ping"}\n',
        b'{"jsonrpc":"2.0","id":1,"method":"ping","params":{"x":Infinity}}\n',
        b'{"jsonrpc":"2.0","id":-Infinity,"method":"ping"}\n',
        b'{"jsonrpc":"2.0","id":"unfinished"\n',
        b'\x0b{"jsonrpc":"2.0","id":"illegal whitespace","method":"ping"}\n',
    ]


@pytest.mark.parametrize("encoding", ["utf-8", "cp500", "utf-16"])
def test_invalid_encoding_and_json_recover_in_real_stdio(encoding):
    # Use the entrypoint as a subprocess and verify stdout using strict JSON.
    raw = b"".join(invalid_frames()) + b" \n" + frame(request("é-図"))
    completed = subprocess.run([sys.executable, "-m", "blindsight.mcp_server"],
                               input=raw, capture_output=True, timeout=30,
                               env={**os.environ, "PYTHONIOENCODING": encoding})
    assert completed.returncode == 0, completed.stderr
    assert completed.stderr == b""
    replies = strict_replies(completed.stdout)
    assert len(replies) == len(invalid_frames()) + 1
    for bad in replies[:-1]:
        error(bad, None, -32700)
    assert replies[-1] == {"jsonrpc": "2.0", "id": "é-図", "result": {}}


@pytest.mark.parametrize("encoding", [None, "cp500"])
def test_default_binary_stdio_rejects_invalid_bytes_and_drains_oversize(monkeypatch, encoding):
    monkeypatch.setattr(mcp_server, "_MAX_FRAME", 128)
    raw = (b"\xff" * 300 + b"\r\n" + b"".join(invalid_frames())
           + frame(request("é-図")) + b"\n" + b"x" * 300)
    stdin = io.TextIOWrapper(io.BytesIO(raw), errors="replace")
    stdout = io.TextIOWrapper(io.BytesIO(), encoding=encoding) if encoding else io.StringIO()
    with monkeypatch.context() as patch:
        patch.setattr(sys, "stdin", stdin)
        patch.setattr(sys, "stdout", stdout)
        assert mcp_server.serve() == 0
    replies = strict_replies(stdout.buffer.getvalue() if encoding else stdout.getvalue())
    assert len(replies) == len(invalid_frames()) + 3
    error(replies[0], None, -32600)
    for bad in replies[1:-2]:
        error(bad, None, -32700)
    assert replies[-2]["id"] == "é-図"
    error(replies[-1], None, -32600)


def test_internal_failure_has_no_exception_details_and_next_request_survives(monkeypatch):
    def failing_list(json_only):
        raise RuntimeError("private internal details")

    monkeypatch.setattr(mcp_server, "_list_tools", failing_list)
    bad, good = exchange(request("list", "tools/list"), request("after"))
    error(bad, "list", -32603)
    assert bad["error"]["message"] == "internal server error"
    assert good["result"] == {}


@pytest.mark.parametrize("protocol", ["2025-06-18", "2024-11-05"])
@pytest.mark.parametrize("params", [{}, {"protocolVersion": None}, {"protocolVersion": False},
    {"protocolVersion": 0}, {"protocolVersion": []}, {"protocolVersion": {}},
    {"protocolVersion": ""}])
def test_invalid_initialize_version_preserves_prior_measurement_mode(tmp_path, protocol, params):
    path = tmp_path / "sample.png"
    Image.new("RGB", (12, 12), "navy").save(path)
    initial, bad, good = exchange(
        request(1, "initialize", params={"protocolVersion": protocol}),
        request(2, "initialize", params=params),
        request(3, "tools/call", params={"name": "describe_image", "arguments": {
            "source": str(path), "modules": ["stats"], "format": "json"}}),
    )
    assert initial["result"]["protocolVersion"] == protocol
    error(bad, 2, -32602)
    assert good["result"]["isError"] is False
    assert ("structuredContent" in good["result"]) == (protocol == "2025-06-18")
