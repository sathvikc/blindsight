"""Installed 10.4 transport check on representative frozen sources."""
import importlib.util,json,sys,tempfile
from pathlib import Path
import tifffile,numpy as np
from PIL import Image,__version__ as pillow
import blindsight
from blindsight.mcp_server import _extract_from_source
from freeze import orientation,proxy,digest,array_hash
HERE=Path(__file__).parent
target,original,fixtures=map(Path,sys.argv[1:4])
assert Path(blindsight.__file__).resolve().is_relative_to(target.resolve()) and pillow=="10.4.0"
spec=importlib.util.spec_from_file_location("wire",HERE.parent/"region-retention"/"verify.py")
wire=importlib.util.module_from_spec(spec);spec.loader.exec_module(wire)
modules=["stats","colors"];calls=[];expected=[]
want={"lunar-dem-u16","orientation2","orientation6","orientation7","be-lzw","le-packbits","icc-gray","bigtiff"}
with tempfile.TemporaryDirectory() as root:
    q=Path(root)/"proxy.png"
    for row in json.loads((HERE/"frozen.json").read_text())["cases"]:
        if row["name"] not in want:continue
        f=str((original if row["root"]=="original" else fixtures)/row["file"])
        assert digest(Path(f).read_bytes())==row["sha256"]
        a=tifffile.imread(f); im=Image.fromarray(proxy(orientation(a,row["orientation"])))
        assert array_hash(np.asarray(im))==row["expected_native_sha256"];im.save(q)
        d=blindsight.extract(f,modules=modules)
        assert d.to_json()["modules"]==blindsight.extract(str(q),modules=modules).to_json()["modules"]
        assert json.loads(wire.call_cli(target,[f,"-m","stats,colors","-f","json"]))==d.to_json()
        args={"source":f,"modules":modules,"format":"json"}
        calls.append(("describe_image",args));expected.append(d.to_json())
        crop=(.125,.2,.875,.8);w,h=im.size;box=tuple(round(v*n) for v,n in zip(crop,(w,h,w,h)))
        im.crop(box).save(q);d=_extract_from_source(f,modules=modules,crop=crop)
        assert d.region["box_pixels"]==list(box)
        assert d.to_json()["modules"]==blindsight.extract(str(q),modules=modules).to_json()["modules"]
        calls.append(("inspect_region",args|dict(zip(("x0","y0","x1","y1"),crop))));expected.append(d.to_json())
    _,res,_=wire.session(target,calls)
    assert all(wire.payload(r)==v==r["structuredContent"] for r,v in zip(res,expected))
print(json.dumps({"pillow":pillow,"version":blindsight.__version__,"cli_overviews":len(want),"mcp_exact":len(expected)},indent=2))
