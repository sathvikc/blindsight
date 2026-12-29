"""Real loopback HTTP and inline source framing. No external network."""
from __future__ import annotations

import base64
import http.server
import io
import json
import threading
from urllib.parse import urlsplit

import pytest
from PIL import Image

from blindsight import mcp_server as mcp


@pytest.fixture
def http_image(monkeypatch):
    buffer = io.BytesIO()
    Image.new("RGB", (10, 8), (17, 34, 51)).save(buffer, format="PNG")
    image = buffer.getvalue()
    n = len(image)
    monkeypatch.setenv("NO_PROXY", "127.0.0.1,localhost")
    monkeypatch.setenv("no_proxy", "127.0.0.1,localhost")

    class Server(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args):
            pass

        def response(self, headers=(), body=image, *, close=True):
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            for key, value in headers:
                self.send_header(key, str(value))
            self.send_header("Connection", "close" if close else "keep-alive")
            self.end_headers()
            self.close_connection = close
            if body:
                self.wfile.write(body)
                self.wfile.flush()

        def do_GET(self):
            route = urlsplit(self.path).path
            try:
                if route == "/redirect":
                    self.send_response(302)
                    self.send_header("Location", "/image")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                if route == "/absence":
                    self.send_error(404)
                    return
                if route.startswith("/raw-header"):
                    raw = {
                        "/raw-header-space": b"Content-Length : 177\r\n",
                        "/raw-header-tab": b"Content-Length\t: 177\r\n",
                        "/raw-header-hidden": b"broken line\r\nContent-Length: 177\r\n",
                        "/raw-header-hidden-conflict": f"Content-Length: {n}\r\nbroken line\r\nContent-Length: {n + 100}\r\n".encode(),
                        "/raw-header-continuation": b" Content-Length: 177\r\n",
                        "/raw-header-empty-name": b": bad\r\n",
                        "/raw-header-transfer": b"Transfer-Encoding : chunked\r\n",
                        "/raw-header-mime": f"Content-Type: multipart/mixed; boundary=a\r\nContent-Length: {n}\r\n".encode(),
                    }[route]
                    self.close_connection = True
                    self.wfile.write(b"HTTP/1.1 200 OK\r\n" + raw + b"Connection: close\r\n\r\n" + image)
                    self.wfile.flush()
                    return
                if route.startswith("/chunked"):
                    # Use real HTTP chunks including their terminator, not a
                    # mocked urlopen response.
                    extra = []
                    if route == "/chunked-both":
                        extra = [("Content-Length", n)]
                    elif route == "/chunked-duplicate":
                        extra = [("Transfer-Encoding", "chunked")]
                    transfer = "chunked " if route == "/chunked-space" else "ChUnKeD"
                    payload = image + b"x" if route == "/chunked-over" else image
                    wire = f"{len(payload):X}\r\n".encode() + payload + b"\r\n"
                    if route != "/chunked-short":
                        wire += b"0\r\n\r\n"
                    # These malformed wire variants document the stdlib's
                    # permissive chunk decoder, not a promised HTTP validator.
                    if route == "/chunked-bad-delimiter":
                        wire = f"{len(payload):X}\r\n".encode() + payload + b"xx0\r\n\r\n"
                    elif route == "/chunked-signed-size":
                        wire = b"+" + wire
                    elif route == "/chunked-no-trailer-blank":
                        wire = wire[:-2]
                    self.response([("Transfer-Encoding", transfer), *extra], wire)
                    return
                if route == "/unknown-transfer":
                    self.response([("Transfer-Encoding", "gzip")])
                    return
                if route == "/no-length":
                    self.response()
                    return
                if route == "/stream-over":
                    self.response(body=image + b"x")
                    return
                fields = {
                    "/image": [n],
                    "/identical": [n, "0" + str(n)],
                    "/combined-identical": [f"{n}, {n}"],
                    "/short": [n + 100],
                    "/negative": [-1],
                    "/signed": ["+" + str(n)],
                    "/text": ["bad"],
                    "/empty": [""],
                    "/non-ascii": ["²"],
                    "/comma-empty": [f"{n}, "],
                    "/conflict": [n, n + 1],
                    "/combined-conflict": [f"{n}, {n + 1}"],
                    "/over": [n + 1],
                    "/long-over": ["9" * 100],
                    "/zero": [0],
                }
                self.response([("Content-Length", value) for value in fields[route]],
                              b"" if route in ("/over", "/long-over", "/zero") else image,
                              close=route != "/combined-identical")
            except (BrokenPipeError, ConnectionResetError):
                pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Server)
    server.daemon_threads = True
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": .01}, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}", image
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


def _call(source, *, protocol="2025-06-18"):
    result = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
         "params": {"name": "describe_image", "arguments": {
             "source": source, "modules": ["stats"], "format": "json"}}},
        protocol_version=protocol,
    )["result"]
    # A rejected source does not take down subsequent requests.
    assert mcp.handle_message({"jsonrpc": "2.0", "id": 3, "method": "ping"})["result"] == {}
    return result


@pytest.mark.parametrize("route", [
    "/image", "/redirect", "/no-length", "/chunked",
    "/identical", "/combined-identical", "/raw-header-mime",
])
def test_valid_http_framing_measures_exact_same_image(http_image, tmp_path, monkeypatch, route):
    base, image = http_image
    # Exact cap is deliberately small; complete image at the boundary is
    # still valid with both declared and undeclared framing.
    monkeypatch.setattr(mcp, "_MAX_DOWNLOAD", len(image))
    path = tmp_path / "same.png"
    path.write_bytes(image)
    local = _call(str(path))["structuredContent"]
    result = _call(base + route)
    assert not result["isError"]
    actual = result["structuredContent"]
    assert actual["source"] == base + route
    assert {k: v for k, v in actual.items() if k != "source"} == {
        k: v for k, v in local.items() if k != "source"}


@pytest.mark.parametrize("route,expected", [
    ("/short", "incomplete HTTP image response"),
    ("/negative", "invalid Content-Length"),
    ("/signed", "invalid Content-Length"),
    ("/text", "invalid Content-Length"),
    ("/empty", "invalid Content-Length"),
    ("/non-ascii", "invalid Content-Length"),
    ("/comma-empty", "invalid Content-Length"),
    ("/conflict", "conflicting Content-Length"),
    ("/combined-conflict", "conflicting Content-Length"),
    ("/chunked-both", "ambiguous HTTP image response"),
    ("/chunked-duplicate", "unsupported HTTP image transfer encoding"),
    ("/unknown-transfer", "unsupported HTTP image transfer encoding"),
    ("/chunked-space", "unsupported HTTP image transfer encoding"),
    ("/chunked-short", "incomplete HTTP image response"),
    ("/absence", "404"),
    ("/raw-header-space", "malformed HTTP image response headers"),
    ("/raw-header-tab", "malformed HTTP image response headers"),
    ("/raw-header-hidden", "malformed HTTP image response headers"),
    ("/raw-header-hidden-conflict", "malformed HTTP image response headers"),
    ("/raw-header-continuation", "malformed HTTP image response headers"),
    ("/raw-header-empty-name", "malformed HTTP image response headers"),
    ("/raw-header-transfer", "malformed HTTP image response headers"),
])
def test_malformed_http_never_reaches_image_decoder(http_image, monkeypatch, route, expected):
    base, _ = http_image
    # A complete PNG in a prematurely closed response must not be decoded.
    monkeypatch.setattr(mcp, "extract_resolved",
                        lambda *_args, **_kwargs: pytest.fail("malformed HTTP body reached decoder"))
    result = _call(base + route)
    assert result["isError"] and "structuredContent" not in result
    assert expected in result["content"][0]["text"]


@pytest.mark.parametrize("route", ["/over", "/long-over", "/stream-over", "/chunked-over"])
def test_http_cap_prevents_decoding(http_image, monkeypatch, route):
    base, image = http_image
    monkeypatch.setattr(mcp, "_MAX_DOWNLOAD", len(image))
    monkeypatch.setattr(mcp, "extract_resolved",
                        lambda *_args, **_kwargs: pytest.fail("oversize HTTP body reached decoder"))
    result = _call(base + route)
    assert result["isError"] and "structuredContent" not in result
    assert f"exceeds {len(image)} bytes" in result["content"][0]["text"]


def test_zero_content_length_is_empty_input_not_a_measured_image(http_image):
    base, _ = http_image
    result = _call(base + "/zero")
    assert result["isError"] and "structuredContent" not in result
    assert "<temporary image>" in result["content"][0]["text"]


@pytest.mark.parametrize("head", [
    "data:image/png;base64,",
    "data:image/PNG;BASE64,",
    "data:image/png;name=chart%20sample;base64,",
    "data:image/png;name=a%3Bb%2Cc%3D;base64,",
    "data:image/png;name=%22a%20b%22;base64,",
    "data:image/png;name=%00%23%7C%5E;base64,",
    "data:image/png;name=abc-_.!~*'&+$;base64,",
    "data:;base64,",
    "data:;charset=UTF-8;base64,",
    "data:application/octet-stream;base64,",
])
def test_valid_base64_uri_keeps_decoded_pixels_and_neutral_label(http_image, head):
    _, image = http_image
    payload = base64.b64encode(image).decode("ascii")
    actual = _call(head + payload)["structuredContent"]
    bare = _call(payload)["structuredContent"]
    assert actual["source"] == "<data URI>" and bare["source"] == "<base64 image>"
    assert {k: v for k, v in actual.items() if k != "source"} == {
        k: v for k, v in bare.items() if k != "source"}


@pytest.mark.parametrize("head,expected", [
    ("data:image/png,", "terminal ;base64 marker"),
    ("data:image/png;base64=1,", "terminal ;base64 marker"),
    ("data:image/png;base64", "no comma"),
    ("data:image/png;base64;base64,", "malformed data: URI media parameter"),
    ("data:image/png;name;base64,", "malformed data: URI media parameter"),
    ("data:image/png;=name;base64,", "malformed data: URI media parameter"),
    ("data:image/png;name=;base64,", "malformed data: URI media parameter"),
    ("data:image/png;name=a\\b;base64,", "malformed data: URI media parameter"),
    ("data:image/png;name=é;base64,", "malformed data: URI media parameter"),
    ("data:image//png;base64,", "malformed data: URI media type"),
    ("data:/png;base64,", "malformed data: URI media type"),
    ("data:image/p ng;base64,", "malformed data: URI media type"),
    ("data:image/png;name=bad%GG;base64,", "malformed data: URI media parameter"),
    ("data:image/png;name=bad%;base64,", "malformed data: URI media parameter"),
    ("data:image/png;name=bad%A;base64,", "malformed data: URI media parameter"),
    ("data:image/png;name=raw#fragment;base64,", "malformed data: URI media parameter"),
    ("data:image/png;name=a|b;base64,", "malformed data: URI media parameter"),
    ("data:image/png;name=a^b;base64,", "malformed data: URI media parameter"),
    ("data:image/png;name=a{b};base64,", "malformed data: URI media parameter"),
])
def test_invalid_data_uri_refuses_before_image_decode(http_image, monkeypatch, head, expected):
    _, image = http_image
    payload = base64.b64encode(image).decode("ascii")
    monkeypatch.setattr(mcp, "extract_resolved",
                        lambda *_args, **_kwargs: pytest.fail("malformed data URI reached decoder"))
    result = _call(head + payload)
    assert result["isError"] and "structuredContent" not in result
    assert expected in result["content"][0]["text"]


@pytest.mark.parametrize("route", [
    "/chunked-bad-delimiter", "/chunked-signed-size", "/chunked-no-trailer-blank",
])
def test_wire_decoder_scope(http_image, tmp_path, route):
    base, image = http_image
    path = tmp_path / "same.png"
    path.write_bytes(image)
    actual = _call(base + route)
    if not actual["isError"]:
        expected = _call(str(path))["structuredContent"]
        got = actual["structuredContent"]
        assert {k: v for k, v in got.items() if k != "source"} == {
            k: v for k, v in expected.items() if k != "source"}
    else:
        assert "structuredContent" not in actual
