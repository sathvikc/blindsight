from pathlib import Path
import struct,zlib,hashlib,json
from PIL import Image
def chunk(t,d):return struct.pack('>I',len(d))+t+d+struct.pack('>I',zlib.crc32(t+d))
sig=b'\x89PNG\r\n\x1a\n';head=chunk(b'IHDR',struct.pack('>2I5B',2,2,8,2,0,0,0));data=chunk(b'IDAT',zlib.compress((b'\0'+b'\x11\x22\x33'*2)*2));end=chunk(b'IEND',b'')
p=Path('inputs/peer-static.png');a=Path('inputs/peer-single-apng.png')
p.write_bytes(sig+head+data+end);a.write_bytes(sig+head+chunk(b'acTL',struct.pack('>2I',1,0))+chunk(b'fcTL',struct.pack('>5I2H2B',0,2,2,0,0,1,10,0,0))+data+end)
with Image.open(a)as im:assert im.n_frames==1 and not im.is_animated and im.custom_mimetype=='image/apng'
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
cases=[dict(id='peer-apng-query',query=str(a),reference=str(p),query_sha256=sha(a),reference_sha256=sha(p),expected_source='query',expected='animated_image'),dict(id='peer-apng-reference',query=str(p),reference=str(a),query_sha256=sha(p),reference_sha256=sha(a),expected_source='reference',expected='animated_image'),dict(id='peer-static-control',query=str(p),reference=str(p),query_sha256=sha(p),reference_sha256=sha(p),expected='complete',count=1)]
Path('apng-freeze.json').write_text(json.dumps(cases,indent=2)+'\n')
