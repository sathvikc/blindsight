"""Freeze original samples and literal truth before measuring any decoder."""
import hashlib, json, struct, sys, zlib
from pathlib import Path
import numpy as np
import png

HERE=Path(__file__).resolve().parent
raw,controls,out=map(Path,sys.argv[1:4])
controls.mkdir(parents=True,exist_ok=True)
sha=lambda b:hashlib.sha256(b).hexdigest()

def chunk(name, data):
    return struct.pack(">I",len(data))+name+data+struct.pack(">I",zlib.crc32(name+data)&0xffffffff)

def chunks(b):
    assert b[:8]==b"\x89PNG\r\n\x1a\n"
    i=8; result=[]
    while i<len(b):
        n,tag=struct.unpack_from(">I4s",b,i)
        assert i+n+12 <=len(b)
        data=b[i+8:i+8+n]
        result.append((tag,data,zlib.crc32(tag+data)&0xffffffff==struct.unpack_from(">I",b,i+8+n)[0]))
        i+=n+12
    return result

def write(path,parts):
    path.write_bytes(b"\x89PNG\r\n\x1a\n"+b"".join(chunk(a,b) for a,b,*_ in parts))

literal=[]
def make(id,key,values,gray,interlaced=False):
    w=len(values); h=4
    f=controls/(id+".png")
    vals=np.asarray(values,dtype=np.uint16).reshape(1,w,-1).repeat(h,axis=0)
    opts=dict(width=w,height=h,greyscale=gray,bitdepth=16,interlace=interlaced)
    if key is not None:opts["transparent"]=(key,) if gray else tuple(key)
    with f.open("wb") as stream:
        png.Writer(**opts).write(stream,vals.reshape(h,-1).tolist())
    literal.append((f,vals,key))
    return f
for k in (0,1,255,256,0x1234,32768,65535):
    adjacent=k+1 if k<65535 else k-1
    a=(k^1)
    make(f"gray-{k:04x}",k,[k,adjacent,a,0,1,255,256,32768,65535,k],True)
key=(0x1234,0x5678,0x9abc)
p=make("rgb-collision",key,[key,(0x1235,0x5678,0x9abc),(0x1234,0x5679,0x9abc),
     (0x1234,0x5678,0x9abd),(0,0,0),(65535,65535,65535),(0xff,0x100,0x101),key],False)
make("rgb-key-zero",(0,0,0),[(0,0,0),(0,0,1),(1,0,0),(0,1,0),(65535,65535,65535)],False)
make("rgb-key-max",(65535,)*3,[(65535,)*3,(65534,65535,65535),(65535,65534,65535),(65535,65535,65534),(0,0,0)],False)
make("rgb-unused",key,[(0x1235,0x5678,0x9abc),(0,0,0),(65535,)*3],False)
make("gray-unused",0x1234,[0x1235,0x1200,0,65535],True)
make("gray-interlaced",0x1234,[0x1234,0x1235,0x1200,0,65535]*3,True,True)
make("rgb-interlaced",key,[key,(0x1235,0x5678,0x9abc),(0,0,0),(65535,)*3]*4,False,True)

# Only metadata corruption; valid cases already have literal truth.
parts=chunks(p.read_bytes());t=next(x for x in parts if x[0]==b"tRNS");i=parts.index(t)
write(controls/"bad-short-key.png",parts[:i]+[(b"tRNS",t[1][:-1],True)]+parts[i+1:])
write(controls/"bad-duplicate-key.png",parts[:i]+[t]+parts[i:])
write(controls/"bad-late-key.png",[x for x in parts if x[0]!=b"tRNS"][:-1]+[t,parts[-1]])
bad=bytearray(p.read_bytes());pos=bad.index(b"tRNS");n=struct.unpack_from(">I",bad,pos-4)[0];bad[pos+4+n]^=1
(controls/"bad-key-crc.png").write_bytes(bad)
(controls/"bad-truncated.png").write_bytes(p.read_bytes()[:-8])
h=bytearray(parts[0][1]);struct.pack_into(">II",h,0,65536,65536)
write(controls/"bounded-oversize.png",[(b"IHDR",bytes(h),True)]+parts[1:])

# 16-bit tagged variant tests that explicit ICC remains refused.
from PIL import ImageCms
# Use a fixed timestamp in the generated profile to keep the bytes deterministic.
icc=bytearray(ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes())
struct.pack_into(">6H",icc,24,2026,1,1,0,0,0);icc[84:100]=b"\0"*16
tagged=controls/"rgb-tagged-key.png";write(tagged,[parts[0],(b"iCCP",b"srgb\0\0"+zlib.compress(icc),True)]+parts[1:])
literal.append((tagged,literal[7][1],key))

def expected(samples,key):
    count=samples.shape[2]
    alpha=(np.all(samples==np.asarray(key),axis=2) if key is not None else np.zeros(samples.shape[:2],bool))
    rgb=samples if count==3 else np.repeat(samples,3,axis=2)
    visual=(rgb>>8).astype(np.uint8)
    visual[alpha]=255
    return alpha,visual

def metadata(f):
    b=f.read_bytes()
    h=struct.unpack(">2I5B",b[16:29])
    return dict(file=f.name,sha256=sha(b),bytes=len(b),width=h[0],height=h[1],bitdepth=h[2],color_type=h[3],interlace=h[6])

rows=[]
for f,samples,key in literal:
    if f==tagged:
        # The tagged control has the same source pixels as rgb-collision.
        samples=next(s for path,s,_ in literal if path==p)
    gray=samples.shape[2]==1
    alpha,visual=expected(samples,(key,) if gray and key is not None else key)
    # Independently decode each controlled literal sample before reduction.
    w,h,decoded,info=png.Reader(filename=str(f)).read()
    read=np.asarray(list(decoded),dtype=np.uint16).reshape(h,w,-1)
    assert np.array_equal(samples,read),(f,samples.shape,read.shape)
    rows.append(metadata(f)|dict(origin="control",kind="keyed",key=list(info["transparent"]),
       raw_samples_sha256=sha(samples.astype(">u2").tobytes()),transparent_pixels=int(alpha.sum()),
       alpha8_sha256=sha(np.where(alpha,0,255).astype("uint8").tobytes()),white_rgb8_sha256=sha(visual.tobytes()),
       literal_values=samples[0].tolist()))

for f in sorted(raw.glob("*.png")):
    m=metadata(f)
    source="actual-survey" if f.name.startswith("commons-") else "published-fixture"
    if "idat_broken" in f.name:
        rows.append(m|dict(origin=source,kind="malformed"));continue
    ch=chunks(f.read_bytes())
    keys=[x[1] for x in ch if x[0]==b"tRNS"]
    k=struct.unpack(">"+"H"*(len(keys[0])//2),keys[0]) if keys and m["color_type"] in (0,2) else None
    record=m|dict(origin=source,kind="survey-nonkey" if source=="actual-survey" else "nonkey",
                  tRNS_chunks=len(keys),chunk_types=[t.decode("ascii") for t,_,_ in ch],
                  valid_chunk_crcs=all(c for _,_,c in ch))
    if m["bitdepth"]==16 and k is not None and m["color_type"] in (0,2):
        w,h,data,info=png.Reader(filename=str(f)).read()
        samples=np.asarray(list(data),dtype=np.uint16).reshape(h,w,-1)
        assert tuple(info["transparent"])==k
        alpha,visual=expected(samples,k)
        record|=dict(kind="keyed",key=list(k),raw_samples_sha256=sha(samples.astype(">u2").tobytes()),
                     transparent_pixels=int(alpha.sum()),alpha8_sha256=sha(np.where(alpha,0,255).astype("uint8").tobytes()),
                     white_rgb8_sha256=sha(visual.tobytes()))
    rows.append(record)
for f in sorted(controls.glob("*.png")):
    if f.name.startswith(("bad-","bounded-")):
        rows.append(metadata(f)|dict(origin="control",kind="bounded-oversize" if f.name.startswith("bounded") else "malformed"))
out.write_text(json.dumps({"cases":rows},indent=2)+"\n")
print(len(rows),"cases",sum(r["kind"]=="keyed" for r in rows),"keyed",sum(r["origin"]=="actual-survey" for r in rows),"actual sources")
