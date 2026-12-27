"""Independent TIFF source/geometry oracle; fixture creation precedes candidate."""
from pathlib import Path
import hashlib,json,sys
import numpy as np
import tifffile

HERE=Path(__file__).parent
def digest(b): return hashlib.sha256(b).hexdigest()
def array_hash(a): return digest(np.ascontiguousarray(a).tobytes())
def orientation(a,code):
    return {1:lambda x:x,2:np.fliplr,3:lambda x:np.rot90(x,2),4:np.flipud,
            5:lambda x:x.T,6:lambda x:np.rot90(x,3),
            7:lambda x:np.rot90(x.T,2),8:np.rot90}[code](a)
def proxy(a):
    return np.repeat(((a.astype(np.uint32)+128)//257).astype(np.uint8)[...,None],3,axis=2)

def controls(folder):
    a=(np.arange(32*24,dtype=np.uint32)*83%65536).astype(np.uint16).reshape(24,32)
    a[:2,:8]=[[0,127,128,129,255,256,257,384],[385,386,32767,32768,32769,65406,65407,65535]]
    ramp=np.arange(65536,dtype=np.uint16).reshape(256,256)
    cases=[]
    def write(name,data,positive,**opts):
        p=folder/(name+".tif")
        tifffile.imwrite(p,data,metadata=None,**opts)
        cases.append({"name":name,"file":p.name,"positive":positive,"literal_sample_hash":array_hash(data.astype(data.dtype.newbyteorder("<")))})
    for code in range(1,9):
        write(f"orientation{code}",a,True,photometric="minisblack",byteorder="<" if code%2 else ">",
              compression=None if code<5 else "deflate",rowsperstrip=7,
              extratags=[(274,"H",1,code,False)])
    for endian in ("<",">"):
        for comp in (None,"deflate","lzw","packbits"):
            write(("le-" if endian=="<" else "be-")+(comp or "raw"),ramp,True,
                  photometric="minisblack",byteorder=endian,compression=comp,rowsperstrip=17)
    write("icc-gray",a,True,photometric="minisblack",iccprofile=Path("/usr/share/color/icc/Gray.icc").read_bytes())
    write("one",np.array([[32768]],np.uint16),True,photometric="minisblack")
    write("white-zero",a,False,photometric="miniswhite")
    write("white-zero-deflate",a,False,photometric="miniswhite",compression="deflate")
    write("signed",a.view(np.int16),False,photometric="minisblack")
    write("float",a.astype(np.float32)/256-50,False,photometric="minisblack")
    write("rgb16",np.repeat(a[...,None],3,axis=2),False,photometric="rgb")
    write("alpha16",np.stack((a,np.full_like(a,65535)),axis=2),False,photometric="minisblack",extrasamples=["unassalpha"])
    write("gray8",(a>>8).astype(np.uint8),False,photometric="minisblack")
    write("bigtiff",a,True,photometric="minisblack",bigtiff=True)
    p=folder/"multi.tif"
    with tifffile.TiffWriter(p) as w:
        w.write(a,metadata=None,photometric="minisblack")
        w.write(a[::-1],metadata=None,photometric="minisblack")
    cases.append({"name":"multi","file":p.name,"positive":False})
    p=folder/"truncated.tif"
    p.write_bytes((folder/"le-raw.tif").read_bytes()[:-1024])
    cases.append({"name":"truncated","file":p.name,"positive":False,"malformed":True})
    return cases

def main():
    original=Path(sys.argv[1]); folder=Path(sys.argv[2]); folder.mkdir(parents=True,exist_ok=True)
    entries=json.loads((HERE/"sources.json").read_text())
    for c in entries:
        assert digest((original/c["file"]).read_bytes())==c["sha256"]
        c["root"]="original"
    generated=controls(folder)
    for c in generated:c["root"]="controls"
    for c in entries+generated:
        p=(original if c["root"]=="original" else folder)/c["file"]
        c["sha256"]=digest(p.read_bytes())
        if c.get("malformed"):continue
        with tifffile.TiffFile(p) as t:
            page=t.pages[0]; data=page.asarray()
            c["shape"]=list(data.shape);c["dtype"]=str(data.dtype); c["byteorder"]=t.byteorder
            c["photometric"]=int(page.photometric);c["bits"]=page.bitspersample
            code=int(page.tags[274].value) if 274 in page.tags else 1
            c["orientation"]=code; c["compression"]=int(page.compression); c["page_count"]=len(t.pages)
            c["sample_sha256"]=array_hash(data.astype(data.dtype.newbyteorder("<")))
            if "literal_sample_hash" in c:assert c["literal_sample_hash"]==c["sample_sha256"]
            if c["positive"]:
                assert data.dtype.kind=="u" and data.dtype.itemsize==2 and page.photometric==1 and len(t.pages)==1
                d=orientation(data,code)
                rgb=proxy(d)
                c["expected_native_sha256"]=array_hash(rgb)
                c["expected_gray_codes"]=int(len(np.unique(rgb[...,0])))
                c["expected_white_pixels"]=int((rgb[...,0]==255).sum())
                c["expected_size"]=list(d.shape[::-1])
    print(json.dumps({"writer":tifffile.__version__,"numpy":np.__version__,"cases":entries+generated},indent=2))
if __name__=="__main__":main()
