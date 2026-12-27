"""Actual OCR position followed by a real MCP inspect_region call."""
import hashlib
from pathlib import Path
import blindsight
from exercise import session,parse_positions,KEYS

source=Path("cdc570.png")
assert hashlib.sha256(source.read_bytes()).hexdigest()=="d9a6aafd0fafc3337b1a7dc87121468e4352126540ffa0a39347c12bd3f20b0b"
read,=session([("read_text",{"source":source.name,"include_positions":True})])
_,lines=parse_positions(read)
coords,_=lines[15]
print("Blindsight "+blindsight.__version__)
print("read_text line 15 (zero-based)")
print("Bounds: "+str(coords))
crop,=session([("inspect_region",{"source":source.name,"modules":["stats"],"format":"json",**dict(zip(KEYS,coords))})])
print("inspect_region:")
if crop["isError"]:
    print(crop["content"][0]["text"])
else:
    print("Crop pixels: "+str(crop["structuredContent"]["region"]["box_pixels"]))
