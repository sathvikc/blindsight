"""Freeze real image inputs and controlled orientation references independently."""
from pathlib import Path
import hashlib,json,struct,sys
import numpy as np
from PIL import Image,ImageDraw,ImageFont
import cv2

root=Path(sys.argv[1]).resolve(); prepared=root/'prepared';prepared.mkdir(exist_ok=True)
fontpath='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rgbsha(a):return hashlib.sha256(a.tobytes()).hexdigest()
def transform(a,k):
    # EXIF IFD0 orientation transform from encoded rows/cols to display.
    return {1:lambda:a,2:lambda:a[:,::-1],3:lambda:a[::-1,::-1],4:lambda:a[::-1],
            5:lambda:a.transpose(1,0,2),6:lambda:np.rot90(a,-1),7:lambda:a.transpose(1,0,2)[::-1,::-1],
            8:lambda:np.rot90(a,1)}[k]()
def strip_jpeg_exif(data):
    # Remove only the EXIF APP1 segment before SOS; preserve compressed samples.
    assert data[:2]==b'\xff\xd8'
    out=bytearray(data[:2]);i=2
    while i<len(data):
        start=i;assert data[i]==255
        while data[i]==255:i+=1
        marker=data[i];i+=1
        if marker==0xda:return bytes(out)+data[start:]
        length=struct.unpack_from('!H',data,i)[0];end=i+length
        if not (marker==0xe1 and data[i+2:i+8]==b'Exif\0\0'):out.extend(data[start:end])
        i=end
    raise ValueError('missing JPEG SOS')
def matte(a):
    if a.shape[2]==3:return a
    v=a.astype(np.uint32);alpha=v[:,:,3:4]
    return ((v[:,:,:3]*alpha+255*(255-alpha)+127)//255).astype(np.uint8)
def independent_reference(path,code,raw_override=None):
    raw_file=prepared/(path.stem+'-without-exif.jpg')
    if path.suffix.lower()=='.jpg':
        raw_file.write_bytes(strip_jpeg_exif(path.read_bytes()))
        with Image.open(raw_file) as im:raw=np.array(im.convert('RGB'))
    else:raw=raw_override
    encoded=matte(raw)
    display=transform(encoded,code) if code in range(1,9) else encoded
    return encoded,display
import urllib.parse
sources=[]
for id,n,code,category,author,license in [
 ('flower','"_13_-_ITALY_-_pink_flower.jpg',8,'botany','Andrea Pavanello, Milano','CC BY-SA 3.0 Italy'),
 ('art','Architectural_art.jpg',6,'architecture','Npgeetha','CC BY-SA 4.0'),
 ('flatiron','Flatiron_Building_in_Fort_Worth,_TX.jpg',6,'architecture','MarciaDianeOT','CC BY-SA 4.0'),
 ('sign','NGO_Showa_Horoji-cho_Ishizaka_sign_20231104.jpg',8,'sign','円周率３パーセント','CC BY-SA 4.0'),
 ('memorial','Memorial_sign_to_Mykola_Kvylovyi_(1).jpg',8,'sign','Venzz','CC BY-SA 4.0'),
 ('crochet','Crochet_flower.jpg',8,'craft','சீதா லெட்சுமி நாராயணன்','CC BY-SA 4.0'),
]:
    p=root/'originals'/n
    assert Image.open(p).getexif().get(274)==code
    sources.append((id,p,'real',category,author,license,'https://commons.wikimedia.org/wiki/File:'+urllib.parse.quote(n),code,None))
im=Image.new('RGB',(600,420),'white');d=ImageDraw.Draw(im);f=ImageFont.truetype(fontpath,34)
d.text((30,20),'ORDER 7391',font=f,fill='black')
d.rectangle((335,20,575,63),fill='blue');d.text((345,22),'READY',font=f,fill='white')
d.text((330,95),'Total 82.15',font=f,fill='black')
d.rectangle((335,155,575,310),outline='black',width=4)
for y in (207,259):d.line((335,y,575,y),fill='black',width=4)
d.line((455,155,455,310),fill='black',width=4)
d.rectangle((340,340,575,395),fill='orange')
q=cv2.QRCodeEncoder_create().encode('DISPLAY-ORDER-7391')
q=Image.fromarray(q).resize((220,220),Image.Resampling.NEAREST).convert('RGB');im.paste(q,(32,90))
upright=np.array(im);rgba=np.concatenate([upright,np.full(upright.shape[:2]+(1,),255,dtype=np.uint8)],axis=2)
rgba[345:405,20:140,3]=0;rgba[345:405,20:140,:3]=(20,70,50);rgba[350:390,160:300,3]=128
def inverse(a,code):return transform(a,{6:8,8:6}.get(code,code))
def tiff_bytes(a,code):
    h,w=a.shape[:2]
    fields=[(256,4,1,w),(257,4,1,h),(258,3,3,0),(259,3,1,1),(262,3,1,2),(273,4,1,0),(274,3,1,code),(277,3,1,3),(278,4,1,h),(279,4,1,w*h*3),(284,3,1,1)]
    offset=8+2+len(fields)*12+4;fields[2]=(258,3,3,offset);fields[5]=(273,4,1,offset+6)
    return b'II'+struct.pack('<HIH',42,8,len(fields))+b''.join(struct.pack('<HHII',*x) for x in fields)+struct.pack('<I3H',0,8,8,8)+a.tobytes()
for code in range(1,9):
    exif=Image.Exif();exif[274]=code;exif[271]='Display control'
    for fmt,ext,a0 in [('JPEG','jpg',upright),('PNG','png',rgba),('TIFF','tiff',upright)]:
        a=inverse(a0,code);p=prepared/f'{fmt.lower()}-{code}.{ext}'
        if fmt=='TIFF':p.write_bytes(tiff_bytes(a,code))
        else:Image.fromarray(a).save(p,format=fmt,exif=exif,**({'quality':94} if fmt=='JPEG' else {}))
        sources.append((f'{fmt.lower()}-{code}',p,'control',fmt,'BlindSight fixture','repo test fixture','',code,a))
for code in (None,0,9):
    p=prepared/f'tag-{code}.png';e=Image.Exif()
    if code is not None:e[274]=code
    Image.fromarray(upright).save(p,exif=e)
    sources.append((f'tag-{code}',p,'control' if code is None else 'reject','tag','BlindSight fixture','repo test fixture','',code,upright))
# Exact low-bit grayscale PNG tRNS keys from raw packed scanlines, with EXIF eXIf
import zlib
def chunk(t,v):return struct.pack('!I',len(v))+t+v+struct.pack('!I',zlib.crc32(t+v)&0xffffffff)
for bits in (1,2,4,8):
    h,w=40,64;maximum=(1<<bits)-1;key=maximum
    gray=np.tile(np.arange(w,dtype=np.uint16)%(maximum+1),(h,1)).astype(np.uint8)
    packed=np.packbits(((gray[:,:,None]>>np.arange(bits-1,-1,-1,dtype=np.uint8))&1).reshape(h,-1),axis=1)
    e=Image.Exif();e[274]=7
    p=prepared/f'gray-key-{bits}.png';p.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('!2IBBBBB',w,h,bits,0,0,0,0))+chunk(b'tRNS',struct.pack('!H',key))+chunk(b'eXIf',e.tobytes()[6:])+chunk(b'IDAT',zlib.compress(b''.join(b'\0'+x.tobytes() for x in packed)))+chunk(b'IEND',b''))
    g=gray*(255//maximum);a=np.stack([g,g,g,np.where(gray==key,0,255).astype(np.uint8)],axis=2)
    sources.append((f'gray-key-{bits}',p,'control','key','BlindSight fixture','repo test fixture','',7,a))
# Supported raw frame1 exists but explicit display contract excludes all animation.
e=Image.Exif();e[274]=6
for fmt,ext in [('PNG','png'),('GIF','gif'),('WEBP','webp')]:
    p=prepared/f'animated-{fmt}.{ext}';a=Image.fromarray(upright[:40,:80]);b=Image.fromarray(upright[40:80,:80])
    a.save(p,format=fmt,save_all=True,append_images=[b],duration=100,loop=0,exif=e)
    sources.append((f'animated-{fmt}',p,'reject','animation','BlindSight fixture','repo test fixture','',None,None))
rows=[]
for id,p,kind,category,author,license,url,code,raw_override in sources:
    row=dict(id=id,file=str(p.relative_to(root)),kind=kind,category=category,author=author,license=license,url=url,sha256=sha(p),code=code)
    if kind!='reject':
        encoded,display=independent_reference(p,code,raw_override)
        h,w=display.shape[:2];box=[round(.10*w),round(.16*h),round(.66*w),round(.81*h)]
        crop=display[box[1]:box[3],box[0]:box[2]]
        ref=prepared/(id+'-display.png');Image.fromarray(display).save(ref)
        cr=prepared/(id+'-crop.png');Image.fromarray(crop).save(cr)
        row.update(encoded_size=list(encoded.shape[:2][::-1]),display_size=[w,h],display_sha256=rgbsha(display),reference=str(ref.relative_to(root)),crop_box=box,crop_sha256=rgbsha(crop),crop_reference=str(cr.relative_to(root)),alpha_counts=None if raw_override is None or raw_override.shape[2]==3 else [int((raw_override[:,:,3]==0).sum()),int(((raw_override[:,:,3]>0)&(raw_override[:,:,3]<255)).sum()),int((raw_override[:,:,3]==255).sum())])
    rows.append(row)
(root/'manifest.json').write_text(json.dumps(rows,indent=2)+'\n')
print(len(rows),'frozen inputs')
