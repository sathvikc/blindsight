"""Independent writer and literal array-orientation/alpha truth."""
import hashlib,json,struct,sys
from pathlib import Path
import numpy as np
import tifffile
from PIL import Image
dest,manifest=map(Path,sys.argv[1:]);dest.mkdir(parents=True,exist_ok=True)
rows=[]
def sha(b):return hashlib.sha256(b).hexdigest()
def orient(a,v):
    return {1:lambda x:x,2:lambda x:x[:,::-1],3:lambda x:x[::-1,::-1],4:lambda x:x[::-1],
            5:lambda x:x.transpose(1,0,2),6:lambda x:np.rot90(x,-1),7:lambda x:x.transpose(1,0,2)[::-1,::-1],8:lambda x:np.rot90(x,1)}[v](a)
for endian in ('<','>'):
    path=dest/('mixed-le.tif' if endian=='<' else 'mixed-be.tif')
    with tifffile.TiffWriter(path,byteorder=endian) as writer:
        for i in range(8):
            h,w=31+i*3,45+i*5
            yy,xx=np.indices((h,w))
            rgb=np.stack(((xx*13+11*i)%256,(yy*9+20*i)%256,(xx*3+yy*5+17)%256),axis=-1).astype('uint8')
            v=i+1
            if i%3==0:
                raw=rgb[:,:,0]
                measured=np.repeat(raw[:,:,None],3,axis=2)
                photo='minisblack';extra=None
            elif i%3==1:
                raw=rgb
                measured=rgb
                photo='rgb';extra=None
            else:
                alpha=((xx%3)*127).astype('uint8');alpha[xx%3==2]=255
                raw=np.concatenate((rgb,alpha[:,:,None]),axis=2)
                measured=((rgb.astype('uint32')*alpha[:,:,None]+255*(255-alpha.astype('uint32')[:,:,None])+127)//255).astype('uint8')
                photo='rgb';extra=['unassalpha']
            writer.write(raw,photometric=photo,extrasamples=extra,compression='deflate' if i%2 else None,
                         metadata=None,rowsperstrip=7,extratags=[(274,'H',1,v,False)])
            result=orient(measured,v)
            rows.append(dict(file=path.name,index=i,encoded_size=[w,h],size=[result.shape[1],result.shape[0]],orientation=v,
                             rgb_sha256=sha(result.tobytes()),alpha=extra is not None))
    for r in rows:
        if r['file']==path.name:r['file_sha256']=sha(path.read_bytes())
# Mutations only of the independent little-endian fixture. Offsets are literal TIFF fields.
raw=bytearray((dest/'mixed-le.tif').read_bytes())
start=struct.unpack_from('<I',raw,4)[0]
def ifd(o):
    n=struct.unpack_from('<H',raw,o)[0]
    return {struct.unpack_from('<H',raw,o+2+12*i)[0]:o+2+12*i for i in range(n)},o+2+12*n
entries,nextfield=ifd(start)
second=struct.unpack_from('<I',raw,nextfield)[0]
sentries,snext=ifd(second)
def bad(name,pos,value,typ,index=1):
    b=bytearray(raw);struct.pack_into('<'+typ,b,pos,value)
    f=dest/(name+'.tif');f.write_bytes(b)
    rows.append(dict(file=f.name,index=index,negative=name,file_sha256=sha(b)))
bad('cycle-prefix',nextfield,start,'I')
bad('cycle-selected',snext,start,'I')
bad('invalid-next',nextfield,len(raw)+8,'I')
bad('invalid-selected-next',snext,len(raw)+8,'I')
bad('oversized-dim',sentries[256]+8,16000001,'I')
bad('orientation-invalid',sentries[274]+8,9,'H')
bad('orientation-count',sentries[274]+4,2,'I')
bad('duplicate-orientation',sentries[277],274,'H')
bad('out-of-bounds-strip',sentries[273]+8,len(raw)+200,'I') # first tag array offset
bad('unsupported-compression',sentries[259]+8,7,'H')
bad('subifd',sentries[305],330,'H') # unknown/subdirectory pointer instead of software
bad('entry-count-cap',second,513,'H')
bad('header-bigtiff',2,43,'H')
rows.append(dict(file='mixed-le.tif',index=8,negative='out-of-range',file_sha256=sha(raw)))
manifest.write_text(json.dumps(rows,indent=2)+'\n')
print(len(rows),sha(manifest.read_bytes()))
