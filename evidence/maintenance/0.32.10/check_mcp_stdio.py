"""Compare installed Blindsight releases with local, synthetic stdio inputs."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from PIL import Image


def request(id_, method, **fields):
    return {"jsonrpc": "2.0", "id": id_, "method": method, **fields}


def frame(message):
    return (json.dumps(message, ensure_ascii=False) + "\n").encode()


def call(id_, name, **args):
    return request(id_, "tools/call", params={"name": name, "arguments": args})


def strict_json(data):
    def reject(token):
        raise ValueError(f"non-JSON token {token}")

    return json.loads(data, parse_constant=reject)


def env_for(path, json_only=False, encoding="utf-8"):
    env = dict(os.environ)
    env.pop("PYTHONPATH", None)
    if path:
        env["PYTHONPATH"] = str(Path(path).resolve())
    env.update(BLINDSIGHT_ENABLE_PLUGINS="0", BLINDSIGHT_MCP_JSON_ONLY=str(int(json_only)),
               PYTHONIOENCODING=encoding)
    return env


def run(command, work, data=None, *, env):
    result = subprocess.run(command, cwd=work, input=data, env=env,
                            capture_output=True, check=True, timeout=60)
    assert result.stderr == b"", result.stderr
    return result.stdout


def normalized_valid(data):
    rows = [strict_json(line) for line in data.splitlines()]
    version = rows[0]["result"]["serverInfo"].pop("version")
    return version, rows


def summarize(data):
    entries = []
    for line in data.splitlines():
        try:
            reply = strict_json(line)
        except (ValueError, UnicodeError):
            entries.append({"invalid_json": line.decode("ascii", errors="backslashreplace")})
            continue
        item = {"id": reply["id"]}
        if "error" in reply:
            item["error"] = reply["error"]["code"]
        else:
            result = reply["result"]
            if "protocolVersion" in result:
                item["negotiated"] = result["protocolVersion"]
            elif "tools" in result:
                item["tools"] = len(result["tools"])
            elif "isError" in result:
                item["isError"] = result["isError"]
                item["structured"] = "structuredContent" in result
            else:
                item["ok"] = True
        entries.append(item)
    return entries


def compare(old, new, old_path, new_path, old_python, new_python):
    tools = (old, new)
    paths = (old_path, new_path)
    args = {"source": "image.png", "modules": ["stats", "colors"], "format": "json"}
    summary = {}
    with TemporaryDirectory() as temp:
        work = Path(temp)
        image = Image.new("RGB", (48, 32), (27, 81, 122))
        image.paste((214, 41, 19), (24, 0, 48, 32))
        image.save(work / "image.png")
        summary["fixture_sha256"] = hashlib.sha256((work / "image.png").read_bytes()).hexdigest()

        valid = []
        for protocol in ("2024-11-05", "2025-03-26", "2025-06-18"):
            for json_only in (False, True):
                frames = [
                    request("init", "initialize", params={"protocolVersion": protocol}),
                    {"jsonrpc": "2.0", "method": "notifications/initialized"},
                    request(1, "tools/list"),
                    call(2, "describe_image", **args),
                    call("crop", "inspect_region", **args, x0=0, y0=0, x1=.5, y1=1),
                    call(3, "describe_image", source="image.png", modules=["stats"], format="text"),
                    call(4, "describe_image", source="missing.png", modules=["stats"]),
                    request(5, "ping"),
                ]
                raw = b"".join(frame(message) for message in frames)
                results = [normalized_valid(run([exe], work, raw, env=env_for(path, json_only)))
                           for exe, path in zip(tools, paths)]
                old_version, baseline = results[0]
                new_version, revised = results[1]
                assert baseline == revised, (protocol, json_only)
                assert len(revised) == 7 and revised[2]["result"]["isError"] is False
                assert ("structuredContent" in revised[2]["result"]) == (protocol == "2025-06-18")
                valid.append({"protocol": protocol, "json_only": json_only,
                              "responses_identical_except_version": len(revised),
                              "old_version": old_version, "new_version": new_version})
        summary["valid_sessions"] = valid

        # No IDs: one-way messages must not affect a modern negotiated session.
        frames = [
            request("init", "initialize", params={"protocolVersion": "2025-06-18"}),
            {"jsonrpc": "2.0", "method": "ping"},
            {"jsonrpc": "2.0", "method": "initialize", "params": {"protocolVersion": "2024-11-05"}},
            {"jsonrpc": "2.0", "method": "tools/call",
             "params": {"name": "describe_image", "arguments": args}},
            call("after", "describe_image", **args),
        ]
        raw = b"".join(frame(message) for message in frames)
        before, after = [summarize(run([exe], work, raw, env=env_for(path)))
                         for exe, path in zip(tools, paths)]
        assert after == [{"id": "init", "negotiated": "2025-06-18"},
                         {"id": "after", "isError": False, "structured": True}]
        summary["one_way_session"] = {"old": before, "new": after}

        # Invalid negotiation inside an already initialized legacy session.
        raw = b"".join(frame(message) for message in [
            request("init", "initialize", params={"protocolVersion": "2024-11-05"}),
            request("bad", "initialize", params={"protocolVersion": []}),
            call("after", "describe_image", **args),
        ])
        before, after = [summarize(run([exe], work, raw, env=env_for(path)))
                         for exe, path in zip(tools, paths)]
        assert after == [{"id": "init", "negotiated": "2024-11-05"},
                         {"id": "bad", "error": -32602},
                         {"id": "after", "isError": False, "structured": False}]
        summary["malformed_negotiation"] = {"old": before, "new": after}

        raw = b"".join(frame(message) for message in [
            request("bad-params", "tools/list", params=42),
            request("bad-name", "tools/call", params={"name": []}),
            request(True, "ping"), request(None, "ping"),
            {"jsonrpc": "wrong", "id": "bad-version", "method": "ping"},
            [], [{"jsonrpc":"2.0", "method":"ping"}, request("batch-ok", "ping"), None],
        ]) + b''.join([
            b'{"jsonrpc":"2.0","id":NaN,"method":"ping"}\n',
            b'\x0b{"jsonrpc":"2.0","id":"bad-space","method":"ping"}\n',
            b'{"jsonrpc":"2.0","id":"incomplete"\n',
            frame(request("recovered-é-図", "ping")),
        ])
        before, after = [summarize(run([exe], work, raw, env=env_for(path)))
                         for exe, path in zip(tools, paths)]
        assert after == [{"id":"bad-params","error":-32602}, {"id":"bad-name","error":-32602},
                         *[{"id":None,"error":-32600}]*4, {"id":"batch-ok","ok":True},
                         {"id":None,"error":-32600}, *[{"id":None,"error":-32700}]*3,
                         {"id":"recovered-é-図","ok":True}]
        summary["malformed_stream"] = {"old": before, "new": after}

        raw = b'{"jsonrpc":"2.0","id":"bad\xff","method":"ping"}\n' + frame(request("after-utf8", "ping"))
        invalid_encoding_results = []
        for exe, path in zip(tools, paths):
            result = subprocess.run([exe], cwd=work, input=raw, capture_output=True,
                                    env=env_for(path), timeout=60)
            invalid_encoding_results.append({
                "returncode": result.returncode,
                "had_unicode_decode_error": b"UnicodeDecodeError" in result.stderr,
                "responses": summarize(result.stdout),
            })
        assert invalid_encoding_results[1] == {
            "returncode": 0, "had_unicode_decode_error": False,
            "responses": [{"id": None, "error": -32700}, {"id": "after-utf8", "ok": True}],
        }
        summary["invalid_utf8_and_recovery"] = {"old": invalid_encoding_results[0],
                                                "new": invalid_encoding_results[1]}

        encodings = []
        raw = frame(request("id-é-図", "ping"))
        expected = {"jsonrpc":"2.0","id":"id-é-図","result":{}}
        for encoding in ("utf-8", "cp500", "utf-16"):
            good = []
            prefixes = []
            for exe, path in zip(tools, paths):
                result = subprocess.run([exe], cwd=work, input=raw, capture_output=True,
                                        env=env_for(path, encoding=encoding), timeout=60)
                try:
                    good.append(result.returncode == 0 and
                                strict_json(result.stdout.decode("utf-8")) == expected)
                except (ValueError, UnicodeError):
                    good.append(False)
                prefixes.append(result.stdout[:12].hex())
            assert good[1]
            encodings.append({"inherited_encoding": encoding, "old_wire_valid_utf8_json": good[0],
                              "new_wire_valid_utf8_json": good[1], "output_prefix_hex": prefixes})
        summary["console_encodings"] = encodings

        cli = [run([str(Path(exe).with_name("blindsight")), "image.png", "-m", "stats,colors", "-f", "json"],
                   work, env=env_for(path)) for exe, path in zip(tools, paths)]
        assert cli[0] == cli[1]
        summary["ordinary_cli_identical_bytes"] = len(cli[0])
        pycode = ("from blindsight import extract; import json; "
                  "print(json.dumps(extract('image.png', modules=['stats','colors']).to_json(), sort_keys=True))")
        desc = [run([python, "-c", pycode], work, env=env_for(path))
                for python, path in zip((old_python, new_python), paths)]
        assert desc[0] == desc[1]
        summary["ordinary_python_identical_bytes"] = len(desc[0])
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("old_mcp")
    parser.add_argument("new_mcp")
    parser.add_argument("old_python")
    parser.add_argument("new_python")
    parser.add_argument("--old-pythonpath")
    parser.add_argument("--new-pythonpath")
    options = parser.parse_args()
    p = os.path.abspath
    print(json.dumps(compare(p(options.old_mcp), p(options.new_mcp), options.old_pythonpath,
                             options.new_pythonpath, p(options.old_python), p(options.new_python)),
                     indent=2, ensure_ascii=True, allow_nan=False))
