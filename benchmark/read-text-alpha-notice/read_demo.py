"""Print an actual installed MCP read_text header excerpt for the real screenshot."""
import hashlib,json
from pathlib import Path
import subprocess,sys

p=Path("texteditor0.png")
assert hashlib.sha256(p.read_bytes()).hexdigest()=="77c4bbf8c4f7fa36198d833c2a318cc9c4626fbf19cf1d49a68b0a27c3af5801"
messages=[
 {"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"read-demo","version":"1"}}},
 {"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"read_text","arguments":{"source":p.name}}},
]
proc=subprocess.run([sys.executable,"-m","blindsight.mcp_server"],input="".join(json.dumps(m)+"\n" for m in messages),text=True,capture_output=True,check=True,timeout=45)
init,result=[json.loads(line)["result"] for line in proc.stdout.splitlines()]
assert not result["isError"]
print("Blindsight "+init["serverInfo"]["version"])
for line in result["content"][0]["text"].splitlines():
    if not line:
        continue
    print(line)
    if line.startswith(("confidence:","No text detected.","OCR unavailable:")):
        break
