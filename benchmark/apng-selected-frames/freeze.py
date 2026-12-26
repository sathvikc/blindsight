"""Freeze real APNG decoded reference hashes and independently authored controls."""
from __future__ import annotations
from hashlib import sha256
import json,struct,subprocess,sys,zlib
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
RAW,OUT=map(Path,sys.argv[1:3]);OUT.mkdir(parents=True,exist_ok=True)
SIG=b"\x89PNG\r\n\x1a\n"
CAP=32_000_000
def digest(a):return sha256(a).hexdigest()
def chunk(t,d):return struct.pack(">I",len(d))+t+d+struct.pack(">I",zlib.crc32(t+d)&0xffffffff)
def records(raw):
    at=8
    while at<len(raw):
        n=struct.unpack_from(">I",raw,at)[0];t=raw[at+4:at+8];d=raw[at+8:at+8+n];at+=n+12
        yield t,d
def metadata(raw):
    chunks=list(records(raw))
    w,h,depth,kind,_,_,interlace=struct.unpack(">IIBBBBB",chunks[0][1])
    count,loop=struct.unpack(">II",next(d for t,d in chunks if t==b"acTL"))
    tags=[t for t,_ in chunks];poster=tags.index(b"IDAT")<tags.index(b"fcTL")
    frames=[]
    for t,d in chunks:
        if t==b"fcTL":
            seq,fw,fh,x,y,num,den,disposal,blend=struct.unpack(">IIIIIHHBB",d)
            frames.append(dict(rect=[x,y,fw,fh],duration_ms=num*1000/(den or 100),disposal=disposal,blend=blend))
    assert len(frames)==count
    return dict(size=[w,h],depth=depth,color_type=kind,interlace=interlace,poster=poster,count=count,loop=loop,frames=frames)
def matte(a):
    v=a.astype(np.uint32)
    return ((v[:,:,:3]*v[:,:,3:4]+255*(255-v[:,:,3:4])+127)//255).astype(np.uint8)
def canonical(a):
    a=a.copy();a[a[:,:,3]==0]=0;return a
def hashes(a):
    return {"rgba_zero_hidden":digest(canonical(a).tobytes()),"white_rgb":digest(matte(a).tobytes())}
def ff(path,n,w,h):
    cmd=["ffmpeg","-v","error","-threads","1","-ignore_loop","1","-i",str(path),"-frames:v",str(n),"-fps_mode","passthrough","-f","rawvideo","-pix_fmt","rgba","-"]
    p=subprocess.run(cmd,capture_output=True,check=True)
    a=np.frombuffer(p.stdout,np.uint8)
    assert a.size==n*w*h*4,(path,n,a.size)
    return a.reshape(n,h,w,4)
def rawscan(a):
    return zlib.compress(b"".join(b"\0"+row.tobytes() for row in a))
def make(name,size,frames,*,poster=None,kind=6,depth=8,plte=None,trns=None,loop=3,split=False):
    w,h=size
    head=chunk(b"IHDR",struct.pack(">IIBBBBB",w,h,depth,kind,0,0,0))
    if plte is not None:head+=chunk(b"PLTE",plte)
    if trns is not None:head+=chunk(b"tRNS",trns)
    head+=chunk(b"acTL",struct.pack(">II",len(frames),loop))
    seq=0
    def idat(a):
        packed=rawscan(a)
        return chunk(b"IDAT",packed[:len(packed)//2])+chunk(b"IDAT",packed[len(packed)//2:]) if split else chunk(b"IDAT",packed)
    if poster is not None:head+=idat(poster)
    for i,(x,y,a,dispose,blend,num,den) in enumerate(frames):
        fh,fw=a.shape[:2]
        head+=chunk(b"fcTL",struct.pack(">IIIIIHHBB",seq,fw,fh,x,y,num,den,dispose,blend));seq+=1
        if i==0 and poster is None:head+=idat(a)
        else:
            packed=rawscan(a);parts=[packed[:len(packed)//2],packed[len(packed)//2:]] if split else [packed]
            for part in parts:head+=chunk(b"fdAT",struct.pack(">I",seq)+part);seq+=1
    path=OUT/(name+".png");path.write_bytes(SIG+head+chunk(b"IEND",b""));return path
def solid(w,h,color):return np.tile(np.array(color,np.uint8),(h,w,1))
def clear(w,h):return np.zeros((h,w,4),np.uint8)
def expected_entry(path,pixels,labels):
    meta=metadata(path.read_bytes());assert len(pixels)==len(labels)
    # Independent FFmpeg comparison to literal controls: fallback is not an
    # animation frame; FFmpeg emits only displayed animation frames.
    try:
        ff_frames=ff(path,meta["count"],*meta["size"]);ff_error=None
    except subprocess.CalledProcessError as exc:
        ff_frames=None;ff_error={"returncode":exc.returncode,"reason":"independent FFmpeg decoder/demuxer refused input"}
    result=[]
    for i,(a,label) in enumerate(zip(pixels,labels)):
        decoder_index=i+int(meta["poster"])
        result.append(dict(index=decoder_index,expected=label,reference=hashes(a) if a is not None else None,
            ffmpeg=hashes(ff_frames[i]) if ff_frames is not None else None,duration_ms=meta["frames"][i]["duration_ms"]))
    return dict(id=path.stem,kind="controlled",sha256=digest(path.read_bytes()),metadata=meta,ffmpeg_error=ff_error,cases=result)
# Independently known displayed canvases constructed by literal assignments.
w,h=48,40;W=np.array([255,230,20,255],np.uint8);R=np.array([240,0,30,255],np.uint8)
a=solid(w,h,[25,50,100,255]);b=solid(20,16,[30,180,40,128]);b[:4,:5]=0
c=solid(10,9,[255,90,0,64]);d=solid(12,10,[200,5,220,255])
p=make("dispose", (w,h),[(0,0,a,0,0,1,20),(6,8,b,1,0,2,25),(8,10,c,2,1,3,100),(30,24,d,0,0,0,0)],split=True)
f0=a.copy();f1=f0.copy();f1[8:24,6:26]=b
prior=f0.copy();prior[8:24,6:26]=0
f2=prior.copy();f2[10:19,8:18]=c
f3=prior.copy();f3[24:34,30:42]=d
controls=[expected_entry(p,[f0,f1,f2,f3],["accept"]*4)]
poster=solid(w,h,[0,0,240,255]);u=solid(14,12,[255,32,12,127]);v=solid(15,11,[20,220,0,255])
p=make("poster",(w,h),[(4,4,u,2,1,1,0),(28,24,v,0,1,2,20)],poster=poster,loop=0)
f0=clear(w,h);f0[4:16,4:18]=u;f1=clear(w,h);f1[24:35,28:43]=v
controls.append(expected_entry(p,[f0,f1],["accept"]*2))
a=solid(w,h,[10,20,30,128]);a[:,24:]=0
b=solid(32,20,[180,70,10,255]);b[:,:12]=0;b[:,24:]=[55,80,230,120]
p=make("binary-clear-over",(w,h),[(0,0,a,0,0,1,10),(8,7,b,0,1,1,10)])
f1=a.copy();f1[7:27,20:32]=b[:,12:24];f1[7:27,32:40]=b[:,24:]
controls.append(expected_entry(p,[a,f1],["accept"]*2))
a=solid(w,h,[255,0,0,128]);b=solid(12,12,[0,255,0,128])
p=make("partial-over-refuse",(w,h),[(0,0,a,0,0,1,10),(8,8,b,0,1,1,10),(0,0,solid(w,h,[0,0,0,255]),0,0,1,10)])
# Explicit partial-alpha overlap is outside the predetermined strict subset;
# a subsequent frame is also refused because its prefix is unsupported.
controls.append(expected_entry(p,[a,None,None],["accept","refuse","refuse"]))
# 8-bit indexed palette with transparent and partial alpha entries.
pal=bytes([220,30,40,0,80,240,50,220,60]);alpha=bytes([255,0,120])
a=np.zeros((h,w),np.uint8);b=np.full((12,14),2,np.uint8);b[:,:4]=1
p=make("palette",(w,h),[(0,0,a,1,0,4,100),(10,8,b,0,1,3,20)],kind=3,plte=pal,trns=alpha)
f0=solid(w,h,[220,30,40,255]);f1=clear(w,h);f1[8:20,14:24]=[50,220,60,120]
controls.append(expected_entry(p,[f0,f1],["accept"]*2))
# 8-bit grayscale transparent key and RGB transparent key.
a=np.full((h,w),100,np.uint8);b=np.full((12,16),200,np.uint8);b[:,:6]=100
p=make("gray-key",(w,h),[(0,0,a,0,0,1,10),(5,6,b,0,0,1,10)],kind=0,trns=struct.pack(">H",100))
f0=clear(w,h);f1=f0.copy();f1[6:18,11:21]=[200,200,200,255]
controls.append(expected_entry(p,[f0,f1],["accept"]*2))
a=solid(w,h,[10,20,30]);b=solid(12,10,[200,30,40]);b[:,:3]=[10,20,30]
p=make("rgb-key",(w,h),[(0,0,a,0,0,1,10),(5,6,b,0,0,1,10)],kind=2,trns=struct.pack(">HHH",10,20,30))
f0=clear(w,h);f1=f0.copy();f1[6:16,8:17]=[200,30,40,255]
controls.append(expected_entry(p,[f0,f1],["accept"]*2))
# Gray-alpha: explicit partial alpha over a fully clear previous canvas.
a=solid(w,h,[40,0]);b=solid(12,10,[110,135])
p=make("gray-alpha",(w,h),[(0,0,a,0,0,1,10),(5,6,b,0,1,1,10)],kind=4)
f0=clear(w,h);f1=f0.copy();f1[6:16,5:17]=[110,110,110,135]
controls.append(expected_entry(p,[f0,f1],["accept"]*2))
# Malformed selected containers: mutate the valid independent APNG with
# re-created CRCs, except the named CRC corruption itself.
good=(OUT/"dispose.png").read_bytes();parts=list(records(good))
def mutate(name,fn):
    out=fn(parts.copy())
    path=OUT/(name+".png");path.write_bytes(SIG+b"".join(chunk(t,d) for t,d in out))
    return dict(id=name,kind="negative",sha256=digest(path.read_bytes()),index=1,expected="refuse")
def change(t,p,f):
    i=next(i for i,v in enumerate(p) if v[0]==t);p[i]=(t,f(p[i][1]));return p
neg=[]
neg.append(mutate("bad-sequence",lambda p:change(b"fdAT",p,lambda d:struct.pack(">I",99)+d[4:])))
neg.append(mutate("bad-count",lambda p:change(b"acTL",p,lambda d:struct.pack(">II",99,0))))
neg.append(mutate("bad-bounds",lambda p:change(b"fcTL",p,lambda d:d[:12]+struct.pack(">I",10000)+d[16:])))
neg.append(mutate("bad-dispose",lambda p:change(b"fcTL",p,lambda d:d[:-2]+b"\x03"+d[-1:])))
neg.append(mutate("bad-blend",lambda p:change(b"fcTL",p,lambda d:d[:-1]+b"\x02")))
neg.append(mutate("missing-ctl",lambda p:[v for v in p if v[0]!=b"acTL"]))
neg.append(mutate("duplicate-actl",lambda p:p[:2]+[p[1]]+p[2:]))
neg.append(mutate("unsupported-depth",lambda p:change(b"IHDR",p,lambda d:d[:8]+b"\x10"+d[9:])))
neg.append(mutate("unsupported-interlace",lambda p:change(b"IHDR",p,lambda d:d[:-1]+b"\x01")))
neg.append(mutate("zlib-extra",lambda p:change(b"IDAT",p,lambda d:d+b"\0")))
for name,blob in [("truncated",good[:-9]),("trailing",good+b"extra"),("bad-crc",good[:29]+bytes([good[29]^1])+good[30:])]:
    q=OUT/(name+".png");q.write_bytes(blob);neg.append(dict(id=name,kind="negative",sha256=digest(blob),index=1,expected="refuse"))
# Real references: select only according to size, frame count, poster and
# declared existing work/index limits, not pixel results or proposal tuning.
sources=json.loads((HERE/"sources.json").read_text());real=[]
for src in sources:
    path=RAW/(src["id"]+".png");raw=path.read_bytes();assert digest(raw)==src["sha256"]
    meta=metadata(raw);w,h=meta["size"];poster=int(meta["poster"])
    last=min(12,meta["count"]-1+poster,31,CAP//(w*h)-1)
    indices=sorted({i for i in (1,2,5,last) if 1<=i<=last})
    n=max(indices)-poster+1
    a=ff(path,n,w,h)
    cases=[dict(index=i,expected="real",reference=hashes(a[i-poster]),duration_ms=meta["frames"][i-poster]["duration_ms"]) for i in indices]
    real.append(dict(id=src["id"],kind="published",sha256=src["sha256"],metadata={**meta,"frames":meta["frames"][:n]},cases=cases))
    print(src["id"],indices,flush=True)
manifest=dict(source_manifest_sha256=digest((HERE/"sources.json").read_bytes()),
              independent_ffmpeg=subprocess.check_output(["ffmpeg","-version"],text=True).splitlines()[0],
              real=real,controls=controls,negatives=neg)
f=HERE/"freeze.json";data=json.dumps(manifest,indent=2)+"\n"
if f.exists():assert f.read_text()==data,"freeze divergence"
else:f.write_text(data)
print(len(real),sum(len(r["cases"]) for r in real),len(controls),len(neg),digest(f.read_bytes()))
