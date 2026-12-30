"""Additional exact PNG low-bit keyed and ICC native tests; frozen before evaluation."""
from pathlib import Path
import struct,zlib,hashlib,json,sys,os
from PIL import Image,ImageCms
import numpy as np
P=Path(__file__).resolve().parent;R=P/'controls';W,H=2048,2049
# Generate authored exact packed low-bit grayscale keys and palette metadata, with values throughout native source.
def chunk(t,d):return struct.pack('!I',len(d))+t+d+struct.pack('!I',zlib.crc32(t+d)&0xffffffff)
for depth in (2,4):
 mx=(1<<depth)-1;v=np.arange(W,dtype=np.uint8)% (mx+1);row=np.packbits(((v[:,None]>>np.arange(depth-1,-1,-1))&1).astype(np.uint8).reshape(-1)).tobytes();raw=(b'\0'+row)*H;header=struct.pack('!2I5B',W,H,depth,0,0,0,0);data=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',header)+chunk(b'tRNS',struct.pack('!H',1))+chunk(b'IDAT',zlib.compress(raw))+chunk(b'IEND',b'');(R/f'gray{depth}-key.png').write_bytes(data)
 # palette keys at matching encoded depth (transparent index1, partial index2).
 pal=bytes([v for i in range(mx+1) for v in (i*255//mx,255-i*255//mx,i*17%256)]);header=struct.pack('!2I5B',W,H,depth,3,0,0,0);tr=bytes([255,0,73]+[255]*(mx-2));(R/f'palette{depth}-key.png').write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',header)+chunk(b'PLTE',pal)+chunk(b'tRNS',tr)+chunk(b'IDAT',zlib.compress(raw))+chunk(b'IEND',b''))
with Image.open(R/'rgb.png') as im:
 im.save(R/'icc-rgb.png',icc_profile=ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes())
# A valid PNG with tRNS placed after IDAT should be rejected if decoder sees it; preserve existing behavior, no wire-validator promise.
header=struct.pack('!2I5B',W,H,8,2,0,0,0);raw=(b'\0'+bytes([45,67,123])*W)*H;(R/'late-key.png').write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',header)+chunk(b'IDAT',zlib.compress(raw))+chunk(b'tRNS',struct.pack('!3H',45,67,123))+chunk(b'IEND',b''))
files=[R/n for n in ('gray2-key.png','gray4-key.png','palette2-key.png','palette4-key.png','icc-rgb.png','late-key.png')];F={'protocol':'Additional synthetic explicit actual raw precision/key headers and ICC tag frozen before comparison. Strict RGB8 large admission and whole-source validated metadata; crop-first equals full source pointwise white matte; ICC remains unconverted native. Late tRNS malformed must follow existing load_visual_source outcome.' ,'cases':[{'source':x.name,'sha256':hashlib.sha256(x.read_bytes()).hexdigest(),'size':[W,H],'box':[1,1,33,30]} for x in files]};(P/'extra-freeze.json').write_text(json.dumps(F,indent=2)+'\n');print(hashlib.sha256((P/'extra-freeze.json').read_bytes()).hexdigest())
