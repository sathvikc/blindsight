"""Measure actual installed PNG key behavior on literal synthetic samples."""
import json, os, struct, zlib
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np
from PIL import ImageFile, __version__ as pillow
from blindsight import extract, __version__ as version
from blindsight.context import load_context
from check_keys import chunk, pack, command_result

def generate(depth,color):
    indices=np.tile(np.array([0,1]*16,dtype=np.uint8),(16,1))
    if color==0:
        row=bytes([0,1]*16); rgb=np.repeat(indices[...,None],3,axis=-1); palette=b""
        key,other=b"\0\0",b"\0\1"
    elif color==2:
        colors=np.array([[0,1,2],[1,2,3]],dtype=np.uint8); rgb=colors[indices]
        row=bytes([0,1,2,1,2,3]*16);palette=chunk(b"PLTE",bytes([0,1,2,1,2,3]))
        key,other=struct.pack(">3H",0,1,2),struct.pack(">3H",1,2,3)
    else:
        colors=np.array([[0,10,20],[30,40,50]],dtype=np.uint8);rgb=colors[indices]
        row=pack([0,1]*16,depth);palette=chunk(b"PLTE",bytes(colors.flatten()))
        key,other=bytes([0,255]),bytes([255,0])
    head=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',32,16,depth,color,0,0,0))
    data=chunk(b"IDAT",zlib.compress((b"\0"+row)*16)); end=chunk(b"IEND",b"")
    alpha=np.where(indices==0,0,255).astype(np.uint8)
    variants=[("ordinary",palette+chunk(b"tRNS",key)+data,alpha),
              ("early-duplicate",palette+chunk(b"tRNS",other)+chunk(b"tRNS",key)+data,None),
              ("late-other",palette+chunk(b"tRNS",key)+data+chunk(b"tRNS",other),None),
              ("late-same",palette+chunk(b"tRNS",key)+data+chunk(b"tRNS",key),None),
              ("oversized-key",palette+chunk(b"tRNS",key+b"\0")+data,None),
              ("late-only",palette+data+chunk(b"tRNS",key),None)]
    valid=chunk(b"tRNS",key)
    variants.append(("checksum",palette+valid[:-1]+bytes([valid[-1]^1])+data,None))
    if palette:
        variants.append(("before-palette",chunk(b"tRNS",key)+palette+data,None))
    if color==3:
        variants.extend([("empty-table",palette+chunk(b"tRNS",b"")+data,np.full_like(indices,255)),
                         ("short-partial",palette+chunk(b"tRNS",b"\x80")+data,np.where(indices==0,128,255).astype(np.uint8)),
                         ("full-partial",palette+chunk(b"tRNS",b"\x80\x40")+data,np.where(indices==0,128,64).astype(np.uint8))])
    else:
        high_key=b"\x01\x00" if color==0 else struct.pack(">3H",256,257,258)
        variants.append(("valid-high-bits",palette+chunk(b"tRNS",high_key)+data,alpha))
    for name,body,a in variants:
        expected=None if a is None else ((rgb.astype(np.uint32)*a[...,None]+255*(255-a[...,None].astype(np.uint32))+127)//255).astype(np.uint8)
        yield name,head+body+end,expected,a

def api(path):
    try:
        obj=extract(path,modules=['stats']).to_json()
        return {'mean':obj['modules']['stats']['data']['channels']['r']['mean'],'alpha':obj.get('image_view')}
    except Exception as exc:
        return {'error':type(exc).__name__+": "+str(exc).replace(str(path),"<image>")}

def direct(path,expected,alpha):
    try:
        ctx=load_context(path,composite_alpha=True)
        counts=ctx.image_view
        want=None
        if alpha is not None and (alpha!=255).any():
            want={'alpha_composite':'#ffffff','alpha_zero_pixels':int((alpha==0).sum()),'alpha_partial_pixels':int(((alpha>0)&(alpha<255)).sum()),'alpha_opaque_pixels':int((alpha==255).sum())}
        result={'mean':float(ctx.rgb[...,0].mean()),'alpha':counts,
                'literal_rgb_exact':None if expected is None else bool(np.array_equal(ctx.rgb,expected)),
                'literal_alpha_exact':None if expected is None else counts==want}
        ctx.pil.close();return result
    except Exception as exc:return {'error':type(exc).__name__+": "+str(exc).replace(str(path),"<image>")}

def main():
    cli=os.environ['PROBE_CLI'];mcp=os.environ['PROBE_MCP'];cases=[]
    with TemporaryDirectory() as td:
        p=Path(td)/"image.png"
        for depth,color in [(8,0),(8,2),(1,3),(2,3),(4,3),(8,3)]:
            for name,raw,expected,alpha in generate(depth,color):
                p.write_bytes(raw)
                case={'depth':depth,'type':color,'case':name,'expected':'refuse' if expected is None else 'measure',
                      'direct':direct(p,expected,alpha),'api':api(p),'cli':command_result(cli,p),'mcp':command_result(mcp,p,'describe_image'),'crop':command_result(mcp,p,'inspect_region')}
                if name=="checksum":
                    ImageFile.LOAD_TRUNCATED_IMAGES=True
                    try:case["relaxed_python"]=api(p)
                    finally:ImageFile.LOAD_TRUNCATED_IMAGES=False
                cases.append(case)
    # Error strings from the CLI may include the temporary local source path.
    print(json.dumps({'blindsight':version,'pillow':pillow,'cases':cases},indent=2).replace(str(p),"<image>"))
if __name__=="__main__":main()
