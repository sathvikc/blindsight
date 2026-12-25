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
# Two authored photos independently licensed MIT, transformed for orientation demonstration.
sources=[]
for family in ('Landscape','Portrait'):
    for code in range(1,9):
        p=root/'recurser'/f'{family}_{code}.jpg'
        sources.append((f'{family.lower()}-{code}',p,'published-oriented-photo',family,
            'Pierre Bouillot' if family=='Landscape' else 'John Salvino','MIT',
            'https://github.com/recurser/exif-orientation-examples/tree/219294e144531b0c01247913cb58b6f5531b5081',code,None))
# Actual camera metadata from independent public sample photos, not artificially rotated.
for id,rel,family,author,license,url,code in [
    ('camera-frog','Fujifilm_FinePix6900ZOOM.jpg','Ianaré Sévi','Ianaré Sévi','CC BY 3.0','https://commons.wikimedia.org/wiki/File:Hylidae_cinerea.JPG',1),
    ('camera-bus','Nikon_COOLPIX_P1.jpg','Mutimaro','Mutimaro','CC BY-SA 3.0','https://commons.wikimedia.org/wiki/File:Miyagikotsu-castle6861.JPG',1),
    ('phone-leaf','mobile/jolla.jpg','Jolla sample','ianare/exif-samples contributor','CC BY-SA 4.0','https://github.com/ianare/exif-samples/tree/5332a9cf0220e9c6c93f88a187daa90808051e10/jpg/mobile',1),
    ('phone-coast','mobile/HMD_Nokia_8.3_5G.jpg','Nokia sample','ianare/exif-samples contributor','CC BY-SA 4.0','https://github.com/ianare/exif-samples/tree/5332a9cf0220e9c6c93f88a187daa90808051e10/jpg/mobile',1),
    ('phone-stairs','mobile/HMD_Nokia_8.3_5G_hdr.jpg','Nokia sample','ianare/exif-samples contributor','CC BY-SA 4.0','https://github.com/ianare/exif-samples/tree/5332a9cf0220e9c6c93f88a187daa90808051e10/jpg/mobile',6),
]:
    sources.append((id,root/'ianare/jpg'/rel,'camera-sample',family,author,license,url,code,None))
# Asymmetric document/UI control with exact colored witness regions and real QR.
im=Image.new('RGB',(640,400),'white');d=ImageDraw.Draw(im);f=ImageFont.truetype(fontpath,36)
d.rectangle((12,12,310,63),fill='blue');d.text((18,19),'TOP 13579',font=f,fill='white')
d.rectangle((375,270,615,380),fill='red');d.rectangle((400,290,590,350),fill='yellow')
d.text((300,90),'Invoice 2468',font=f,fill='black')
d.rectangle((300,150,595,250),outline='black',width=4);d.line((450,150,450,250),fill='black',width=4);d.line((300,200,595,200),fill='black',width=4)
q=cv2.QRCodeEncoder_create().encode('ORIENTATION-CONTROL')
q=Image.fromarray(q).resize((200,200),Image.Resampling.NEAREST).convert('RGB');im.paste(q,(20,95))
raw=np.array(im);rgba=np.concatenate([raw,np.full(raw.shape[:2]+(1,),255,dtype=np.uint8)],axis=2)
rgba[310:390,:150,3]=0;rgba[310:390,:150,:3]=(20,70,50);rgba[275:310,160:250,3]=128
for code in range(1,9):
    exif=Image.Exif();exif[274]=code;exif[271]='Synthetic control'
    for fmt,ext,a in [('JPEG','jpg',raw),('PNG','png',rgba),('TIFF','tiff',raw)]:
        p=prepared/f'{fmt.lower()}-{code}.{ext}'
        image=Image.fromarray(a)
        if fmt=='TIFF':
            # Explicit raw TIFF strip, encoded dimensions and orientation tag.
            h,w=a.shape[:2]
            fields=[(256,4,1,w),(257,4,1,h),(258,3,3,0),(259,3,1,1),(262,3,1,2),(273,4,1,0),(274,3,1,code),(277,3,1,3),(278,4,1,h),(279,4,1,w*h*3),(284,3,1,1)]
            offset=8+2+len(fields)*12+4
            fields[2]=(258,3,3,offset);fields[5]=(273,4,1,offset+6)
            p.write_bytes(b'II'+struct.pack('<HIH',42,8,len(fields))+b''.join(struct.pack('<HHII',*x) for x in fields)+struct.pack('<I3H',0,8,8,8)+a.tobytes())
        else:image.save(p,format=fmt,exif=exif,**({'quality':94} if fmt=='JPEG' else {}))
        sources.append((f'{fmt.lower()}-{code}',p,'controlled',fmt,'BlindSight fixture','repo test fixture','',code,a))
for code in (None,0,9):
    p=prepared/f'control-{code}.png';e=Image.Exif()
    if code is not None:e[274]=code
    Image.fromarray(raw).save(p,exif=e)
    sources.append((f'control-{code}',p,'negative','PNG','BlindSight fixture','repo test fixture','',code,raw))
rows=[]
for id,p,kind,family,author,license,url,code,raw_override in sources:
    encoded,display=independent_reference(p,code,raw_override)
    frame=display if p.suffix=='.tiff' and code in range(2,9) else encoded
    frame_name='display' if frame is display and code in range(2,9) and p.suffix=='.tiff' else 'encoded'
    h,w=frame.shape[:2];box=[round(.1*w),round(.2*h),round(.6*w),round(.8*h)]
    crop=frame[box[1]:box[3],box[0]:box[2]]
    ref=prepared/(id+'-frame.png');Image.fromarray(frame).save(ref)
    cr=prepared/(id+'-crop.png');Image.fromarray(crop).save(cr)
    rows.append(dict(id=id,file=str(p.relative_to(root)),kind=kind,family=family,author=author,license=license,url=url,sha256=sha(p),code=code,encoded_size=list(encoded.shape[:2][::-1]),display_size=list(display.shape[:2][::-1]) if code in range(1,9) else None,frame=frame_name,frame_size=[w,h],frame_sha256=rgbsha(frame),reference=str(ref.relative_to(root)),crop_box=box,crop_sha256=rgbsha(crop),crop_reference=str(cr.relative_to(root))))
(root/'manifest.json').write_text(json.dumps(rows,indent=2)+'\n')
print(len(rows),'frozen inputs')
