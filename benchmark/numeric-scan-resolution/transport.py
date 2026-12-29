"""One actual installed interface check, from the pre-frozen native scan directory."""
import hashlib,json,subprocess,sys
from pathlib import Path
import cv2
from blindsight import extract

cv2.setNumThreads(1)
p="page1-300.png"
limit=2000
d=extract(p,modules=["ocr"],ocr_word_limit=limit).to_json()

def call(args,stdin=None):
    return subprocess.run([sys.executable,*args],input=stdin,text=True,capture_output=True,
                          check=True,timeout=90).stdout

cli=json.loads(call(["-m","blindsight",p,"-m","ocr","--ocr-word-limit",str(limit),"-f","json"]))
req=[{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18",
      "capabilities":{},"clientInfo":{"name":"numeric-scan","version":"1"}}},
     {"jsonrpc":"2.0","method":"notifications/initialized"},
     {"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"describe_image",
      "arguments":{"source":p,"modules":["ocr"],"ocr_word_limit":limit,"format":"json"}}}]
r=json.loads(call(["-m","blindsight.mcp_server"],"".join(json.dumps(x)+"\n" for x in req)).splitlines()[-1])["result"]
assert not r["isError"] and d==cli==r["structuredContent"]==json.loads(r["content"][0]["text"])
data=d["modules"]["ocr"]["data"]
f=json.load(open("results.json"))[0]["methods"][1]
hashtext=hashlib.sha256(data["text"].encode()).hexdigest()
assert f["text_sha256"]==hashtext and f["word_count"]==data["word_count"] and f["word_boxes_count"]==data["word_boxes_count"]
proof=dict(image=p,limit=limit,word_count=data["word_count"],
           word_boxes_count=data["word_boxes_count"],word_boxes_truncated=data["word_boxes_truncated"],
           text_sha256=hashtext,descriptor_sha256=hashlib.sha256(json.dumps(d,sort_keys=True).encode()).hexdigest(),
           full_api_cli_mcp_equal=True)
Path("transport.json").write_text(json.dumps(proof,indent=2)+"\n")
