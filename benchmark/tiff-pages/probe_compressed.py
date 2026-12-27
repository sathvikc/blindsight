"""Supplementary post-freeze shortening test; retain source and mutant hashes."""
import hashlib,json,struct,sys
from pathlib import Path
from blindsight.context import load_context
original,controls,out=map(Path,sys.argv[1:])
rows=[]
for label,src in [('g4',original/'arene.tif'),('deflate',controls/'mixed-le.tif')]:
    raw=bytearray(src.read_bytes());source_sha=hashlib.sha256(raw).hexdigest()
    e='<' if raw[:2]==b'II' else '>'
    o=struct.unpack_from(e+'I',raw,4)[0]
    o=struct.unpack_from(e+'I',raw,o+2+12*struct.unpack_from(e+'H',raw,o)[0])[0]
    n=struct.unpack_from(e+'H',raw,o)[0]
    for k in range(n):
        pos=o+2+12*k;t,typ,count=struct.unpack_from(e+'HHI',raw,pos)
        if t==279:
            at=pos+8 if count*(2 if typ==3 else 4)<=4 else struct.unpack_from(e+'I',raw,pos+8)[0]
            struct.pack_into(e+('H' if typ==3 else 'I'),raw,at,1)
            break
    else:raise AssertionError('strip counts missing')
    mutant=controls/(label+'-truncated-code.tif');mutant.write_bytes(raw)
    try:load_context(mutant,composite_alpha=True,page_index=1)
    except Exception as exc:rows.append(dict(compression=label,source_sha256=source_sha,mutant_sha256=hashlib.sha256(raw).hexdigest(),page_index=1,first_strip_declared_bytes=1,refused=True,reason=str(exc)))
    else:raise AssertionError(label)
out.write_text(json.dumps(rows,indent=2)+'\n')
