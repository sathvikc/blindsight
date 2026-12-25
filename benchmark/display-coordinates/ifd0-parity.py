"""Replay malformed and valid file-backed orientation cases using installed builds."""
from pathlib import Path
import json,runpy,tempfile
from blindsight import extract
from blindsight.mcp_server import _extract_from_source

fixtures=runpy.run_path(str(Path(__file__).parents[2]/"tests/test_display_ifd0.py"))
raw_tiff,embedded=fixtures["raw_tiff"],fixtures["embedded"]
bad=fixtures["BAD_ORIENTATIONS"]
def result(p,mode,crop=False):
    try:
        if crop:
            d=_extract_from_source(str(p),modules=["stats","colors","exif"],crop=(0,0,1,.5),coordinate_frame=mode).to_json()
        else:
            d=extract(str(p),modules=["stats","colors","exif"],coordinate_frame=mode).to_json()
        d.pop("source")
        return {"ok":True,"data":d}
    except Exception as exc:
        return {"ok":False,"error":str(exc)}
with tempfile.TemporaryDirectory() as tmp:
    for fmt in ("TIFF","JPEG","PNG"):
        for endian in ("<",">"):
            for k,orientation in enumerate([[],[(3,1,1)],[(3,1,6)],*bad]):
                path=Path(tmp)
                p=raw_tiff(path,endian,orientation)[0] if fmt=="TIFF" else embedded(path,fmt,endian,orientation)
                row=dict(id=f"{fmt}-{endian}-{k}",valid=k<3)
                for mode in ("native","display"):
                    row[mode]=result(p,mode)
                    row[mode+"_crop"]=result(p,mode,True)
                print(json.dumps(row),flush=True)
