"""Run the guide's real QR and MCP examples against an installed wheel."""
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from urllib.parse import unquote

from blindsight import extract

ROOT = Path(__file__).resolve().parents[4]
FILES = ["docs/reference/reading-images.md", "docs/reference/image-inputs.md",
         "docs/guides/mcp.md", "docs/reference/mcp-results.md"]
QR = ROOT / "examples/images/qr_code.png"


def read(relative):
    return (ROOT / relative).read_text(encoding="utf-8")


def headings(text):
    return {re.sub(r"[^\w\- ]", "", line.strip().lower()).replace(" ", "-")
            for line in re.findall(r"^#{1,6} (.+)$", text, flags=re.M)}


def check_links():
    local = 0
    for name in FILES:
        page = ROOT / name
        for link in re.findall(r"\]\(([^()\s]+)\)", read(name)):
            if "://" in link: continue
            rel, _, anchor = link.partition("#")
            target = (page.parent / unquote(rel)).resolve() if rel else page
            assert target.is_file(), (name, link)
            if anchor:
                assert unquote(anchor) in headings(target.read_text()), (name, link)
            local += 1
    return local


def main():
    local = check_links()
    code_doc = read(FILES[0])
    command, fields = re.search(r"```bash\n(blindsight examples/[^\n]+)\n```.*?```json\n([^\n]+)\n```", code_doc, re.S).groups()
    expected = json.loads(fields)
    cli = subprocess.run([str(Path(sys.executable).with_name("blindsight")), *command.split()[1:]],
                         capture_output=True, text=True, check=True, cwd=ROOT)
    api = extract(str(QR), modules=["codes"]).to_json()
    assert json.loads(cli.stdout)["modules"]["codes"] == api["modules"]["codes"]
    assert api["modules"]["codes"]["data"]["codes"] == expected
    guide_args, = [json.loads(v) for v in re.findall(r"```json\n(.*?)\n```", read(FILES[2]), re.S)
                   if '"source":' in v]
    protocol = json.loads(re.search(r"```json\n(.*?)\n```", read(FILES[3]), re.S).group(1))
    assert protocol["params"]["arguments"] == guide_args
    protocol["params"]["arguments"]["source"] = str(QR)
    for version in ["2025-06-18", "2025-03-26", "2024-11-05"]:
        requests = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
                "protocolVersion": version, "clientInfo": {"name":"guide-check","version":"1"},
                "capabilities": {}}},
            {"jsonrpc":"2.0", "method":"notifications/initialized"},
            {"jsonrpc":"2.0", "id":3, "method":"tools/list"},
            protocol]
        with tempfile.TemporaryDirectory() as unrelated:
            result = subprocess.run([str(Path(sys.executable).with_name("blindsight-mcp"))],
                                    cwd=unrelated, text=True, capture_output=True, check=True,
                                    input="".join(json.dumps(r)+"\n" for r in requests), timeout=30)
        replies = {r["id"]:r["result"] for r in map(json.loads, result.stdout.splitlines())}
        assert replies[1]["protocolVersion"] == version and len(replies[3]["tools"]) == 11
        response = replies[2]
        assert not response["isError"]
        text = json.loads(response["content"][0]["text"])
        assert text["modules"]["codes"] == api["modules"]["codes"]
        if version == "2025-06-18":
            assert response["structuredContent"] == text
        else:
            assert "structuredContent" not in response
    print(f"{local} local links/anchors passed; actual QR value matched Python, CLI, three MCP sessions.")


if __name__ == "__main__":
    main()
