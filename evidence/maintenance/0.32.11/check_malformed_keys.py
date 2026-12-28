"""Actual installed Python/CLI/MCP duplicate-key and strict-scope checks."""
import json, os, struct
from pathlib import Path
from tempfile import TemporaryDirectory
from PIL import __version__ as pillow_version
from blindsight import extract, __version__ as bs_version
from check_keys import png, chunk, command_result

def main():
    cli = os.environ["PROBE_CLI"]
    mcp = os.environ["PROBE_MCP"]
    cases=[]
    with TemporaryDirectory() as directory:
        path=Path(directory)/"image.png"
        raw,_=png(2,6)
        valid=[
            ("ordinary-key",png(2,2)[0]),
            ("masked-key",raw),
            ("masked-old-regression-key7",png(2,7)[0]),
            ("late-same-key",raw[:-12]+chunk(b"tRNS",struct.pack(">H",6))+raw[-12:]),
            ("late-other-key",raw[:-12]+chunk(b"tRNS",struct.pack(">H",1))+raw[-12:]),
            ("early-duplicate",raw[:33]+chunk(b"tRNS",struct.pack(">H",1))+raw[33:]),
            ("late-only",raw[:33]+raw[47:-12]+raw[33:47]+raw[-12:]),
        ]
        for name,data in valid:
            path.write_bytes(data)
            try:
                obj=extract(path,modules=["stats"]).to_json()
                api={"mean":obj["modules"]["stats"]["data"]["channels"]["r"]["mean"],
                     "alpha":obj.get("image_view")}
            except Exception as exc:
                api={"error":str(exc)}
            cases.append({"case":name,"api":api,"cli":command_result(cli,path),
                          "mcp":command_result(mcp,path,"describe_image"),
                          "crop":command_result(mcp,path,"inspect_region")})
    print(json.dumps({"pillow":pillow_version,"blindsight":bs_version,"cases":cases},indent=2))

if __name__=="__main__":
    main()
