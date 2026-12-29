"""Generate reproducible comparisons from CC0 source pixels, not altered visual claims."""
from pathlib import Path
import hashlib,json,subprocess,sys
import cv2,numpy as np
from scipy.ndimage import label,find_objects
from blindsight import compare_pixel_changes

root=Path(sys.argv[1]); mode=sys.argv[2]
manifest=json.loads(Path(__file__).with_name("sources.json").read_text())
rows=[]
for source in manifest:
    path=root/source["file"]
    assert hashlib.sha256(path.read_bytes()).hexdigest()==source["sha256"]
    if source["role"] == "gray-alpha16-negative":
        kwargs = {"sample_mode": "gray16"} if mode == "candidate" else {}
        result = compare_pixel_changes(path,path,**kwargs)
        assert result["status"] == "abstain" and result["reason"] == "unsupported_sample_depth"
        rows.append({"file":source["file"],"variant":"unsupported-gray-alpha16","observed":result})
        continue
    a=cv2.imread(str(path),cv2.IMREAD_UNCHANGED)
    assert a.dtype==np.uint16 and a.ndim==2
    raw=subprocess.check_output(["magick",str(path),"-depth","16","-endian","MSB","gray:-"])
    ref=np.frombuffer(raw,dtype=">u2").reshape(a.shape)
    assert np.array_equal(a,ref),source["file"]
    # A lossy 8-bit export saved again as 16-bit cannot recover precision.
    rounded=((a.astype(np.uint32)+128)//257).astype(np.uint16)
    degraded=rounded*257
    # A local numerical change intentionally below the nearest-code reduction.
    masked=a.copy()
    domain=masked[20:36,30:46]; before=domain.copy()
    # Choose the neighboring code in the same quantization bin.
    domain[:]=np.where(((domain.astype(np.uint32)+128)%257==256)|(domain==65535),domain-1,domain+1)
    assert np.all(domain!=before)
    assert np.array_equal((masked.astype(np.uint32)+128)//257,rounded)
    for name,b in [("lossless-rewrite",a),("8-bit-roundtrip",degraded),("sub-code-local-edit",masked)]:
        derived=root/(path.stem+"-"+name+".png")
        assert cv2.imwrite(str(derived),b)
        rawb=subprocess.check_output(["magick",str(derived),"-depth","16","-endian","MSB","gray:-"])
        refb=np.frombuffer(rawb,dtype=">u2").reshape(a.shape)
        assert np.array_equal(refb,b)
        for crop in [None,[30/a.shape[1],20/a.shape[0],46/a.shape[1],36/a.shape[0]]]:
            mask=ref!=refb
            if crop is not None: mask=mask[20:36,30:46]
            components,n=label(mask,structure=np.ones((3,3),dtype=np.uint8))
            boxes=[]
            if n<=128:
                for i,(ys,xs) in enumerate(find_objects(components),1):
                    boxes.append([xs.start,ys.start,xs.stop,ys.stop,int(np.sum(components[ys,xs]==i))])
                boxes.sort(key=lambda v:(v[1],v[0],v[3],v[2],v[4]))
            expected={"changed_pixels":int(mask.sum()),"components":int(n),"regions":boxes}
            kwargs={"crop":crop}
            if mode=="candidate": kwargs["sample_mode"]="gray16"
            result=compare_pixel_changes(path,derived,**kwargs)
            observed={k:result[k] for k in ("status","changed_pixels","components")}
            observed["regions"]=[r["box_pixels"]+[r["pixels"]] for r in result["regions"]]
            observed["reason"]=result.get("reason")
            if mode=="candidate":
                assert observed["status"]==("component_cap" if n>128 else "compared")
                assert all(observed[k]==expected[k] for k in expected),(source["file"],name,crop,observed,expected)
            else:
                assert observed["status"]=="abstain" and observed["reason"]=="unsupported_sample_depth"
            rows.append({"file":source["file"],"variant":name,"crop":crop,"expected":expected,"observed":observed})
print(json.dumps(rows,indent=2))
