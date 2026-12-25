"""Independent decoder/frame-key fixtures for a bounded raster-frame contract."""
from pathlib import Path
import hashlib,json,struct,subprocess,sys,zlib,binascii
from PIL import Image,ImageDraw,ImageFont
import numpy as np
import cv2

root=Path(sys.argv[1]).resolve();dest=root/'prepared';dest.mkdir(exist_ok=True)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def pixels(a):return hashlib.sha256(a.tobytes()).hexdigest()
def matte(a):
    v=a.astype(np.uint32)
    return ((v[:,:,:3]*v[:,:,3:4]+255*(255-v[:,:,3:4])+127)//255).astype(np.uint8)

sources=json.loads((root/'commons.json').read_text())
authors={'gif-jump':'Andrikkos','gif-orbit':'Thierry Dugnolle','apng-ball':'Holger Will','apng-cuki':'Dimasprase'}
for r in sources:
    r['author']=authors.get(r['id'],r['author'])
    r['family']=r['author']
    r['kind']='published'
for n,author,lic in [('animation-loading1','Mallikarjunharalalli','CC0'),('walk-cycle','Persian Poet Gal','CC BY 3.0')]:
    p=root/'gifgrep/gifdecode/testdata'/f'{n}.gif'
    sources.append(dict(id=n,file=str(p.relative_to(root)),sha256=sha(p),kind='published',family=author,author=author,license=lic,
        page='https://commons.wikimedia.org/wiki/File:'+('Animation_-_Loading1.gif' if n=='animation-loading1' else 'Walk-Cycle.gif'),
        url=f'https://raw.githubusercontent.com/steipete/gifgrep/bdd0a8d29574dc885a31be04102ae143921e321d/gifdecode/testdata/{n}.gif'))
for ext in ('GIF','PNG','WEBP'):
    p=root/'fixture-images'/('animated.'+ext)
    sources.append(dict(id='fixture-'+ext.lower(),file=str(p.relative_to(root)),sha256=sha(p),kind='published-fixture',
       family='59naga same animation',author='59naga fixture-images contributors',license='MIT as published',
       page='https://github.com/59naga/fixture-images/tree/7b8e9bcae5a5f6e6dd6827e02014e925f15bdcbd',
       url='https://raw.githubusercontent.com/59naga/fixture-images/7b8e9bcae5a5f6e6dd6827e02014e925f15bdcbd/animated.'+ext))
def add(name,ext,frames,**kw):
    p=dest/f'{name}.{ext}';frames[0].save(p,save_all=True,append_images=frames[1:],**kw)
    sources.append(dict(id=name,file=str(p.relative_to(root)),sha256=sha(p),kind='controlled',family=name,author='BlindSight fixture',license='repo test fixture',page='',url=''))
    return p
# Known per-frame document/UI text, with a real later-frame QR.
w,h=320,240; font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',24)
q=cv2.QRCodeEncoder_create().encode('FRAME-ONLY-2468')
qr=Image.fromarray(q).resize((160,160),Image.Resampling.NEAREST).convert('RGBA')
frames=[]
for i in range(4):
    im=Image.new('RGBA',(w,h),'white');d=ImageDraw.Draw(im);d.text((8,8),f'FRAME {i} STATUS',font=font,fill='black')
    d.rectangle((220,80,300,210),fill=['red','blue','green','yellow'][i])
    if i==2:im.paste(qr,(10,55))
    frames.append(im)
add('gif-document','gif',frames,duration=[40,90,160,230],loop=2,disposal=[1,1,2,1],optimize=False)
add('webp-document','webp',frames,duration=[40,90,160,230],loop=2,lossless=True,exact=True)
# Independent known WebP lossless full-frame partial-alpha targets.
partial=[]
for i in range(4):
    a=np.zeros((80,96,4),dtype=np.uint8);a[10:44,5+i*10:40+i*10]=[120+20*i,30,100,128];a[46:69,55:85]=[20,200,40,255]
    partial.append(Image.fromarray(a))
add('webp-alpha','webp',partial,duration=[20,75,180,350],loop=0,lossless=True,exact=True)
# GIF disposal/offset previous/background on transparent palette frames.
gif=[]
for i in range(4):
    im=Image.new('P',(96,80),0);im.putpalette([0,0,0,255,0,0,0,255,0,0,0,255,255,255,0]+[0]*753)
    ImageDraw.Draw(im).rectangle((5+12*i,5+7*i,36+12*i,35+7*i),fill=i+1);gif.append(im)
add('gif-disposal','gif',gif,duration=[50,70,90,110],loop=0,transparency=0,disposal=[1,2,3,1],optimize=False)
# One repeated/static GIF frame (Pillow may merge visually identical frames;
# duplicate the actual image block, preserving two distinct encoded delays).
p=dest/'gif-repeat.gif';single=Image.new('P',(48,48),1);single.putpalette([0,0,0,0,0,255]+[0]*762)
single.save(p,save_all=False,duration=60,loop=1)
blob=p.read_bytes();gce=blob.index(b'\x21\xf9\x04');image_descriptor=blob.index(b'\x2c',gce+8); assert blob[-1:]==b'\x3b'
block=blob[image_descriptor:-1];p.write_bytes(blob[:-1]+b'\x21\xf9\x04\x00\x0b\x00\x00\x00'+block+b'\x3b')
sources.append(dict(id='gif-repeat',file=str(p.relative_to(root)),sha256=sha(p),kind='controlled',family='gif-repeat',author='BlindSight fixture',license='repo test fixture',page='',url=''))
# Hand-encoded APNG poster + partial-alpha-over discrepancy, plus one-frame APNG.
def chunk(t,p):return struct.pack('!I',len(p))+t+p+struct.pack('!I',binascii.crc32(t+p)&0xffffffff)
def fc(n,w,h,x,y,disp,blend,delay=1,den=10):return chunk(b'fcTL',struct.pack('!5I2H2B',n,w,h,x,y,delay,den,disp,blend))
def scan(a):return zlib.compress(b''.join(b'\0'+r.tobytes() for r in a))
def header(w,h,n,loop=0):return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('!2I5B',w,h,8,6,0,0,0))+chunk(b'acTL',struct.pack('!II',n,loop))
a=np.full((80,96,4),(255,0,0,128),np.uint8);b=np.full((40,48,4),(0,255,0,128),np.uint8)
p=dest/'apng-alpha-over.png';p.write_bytes(header(96,80,2)+fc(0,96,80,0,0,0,0)+chunk(b'IDAT',scan(a))+fc(1,48,40,16,16,0,1)+chunk(b'fdAT',struct.pack('!I',2)+scan(b))+chunk(b'IEND',b''))
poster=np.full((80,96,4),(20,20,200,255),np.uint8)
p2=dest/'apng-poster.png';p2.write_bytes(header(96,80,2,2)+chunk(b'IDAT',scan(poster))+fc(0,96,80,0,0,0,0)+chunk(b'fdAT',struct.pack('!I',1)+scan(a))+fc(2,48,40,16,16,2,1)+chunk(b'fdAT',struct.pack('!I',3)+scan(b))+chunk(b'IEND',b''))
p3=dest/'apng-one.png';p3.write_bytes(header(96,80,1,1)+fc(0,96,80,0,0,0,0)+chunk(b'IDAT',scan(a))+chunk(b'IEND',b''))
for p in (p,p2,p3):sources.append(dict(id=p.stem,file=str(p.relative_to(root)),sha256=sha(p),kind='controlled',family=p.stem,author='BlindSight fixture',license='repo test fixture',page='',url=''))
# ordinary still controls retain complete text/JSON bytes
for ext in ('png','gif','webp'):
    p=dest/f'still-{ext}.{ext}';Image.new('RGB',(96,80),'navy').save(p)
    sources.append(dict(id=p.stem,file=str(p.relative_to(root)),sha256=sha(p),kind='still',family=p.stem,author='BlindSight fixture',license='repo test fixture',page='',url=''))

# Independent container metadata parser, used only for benchmark truth.
def gif_metadata(data):
    pos=13
    if data[10]&128:pos+=3*(2**((data[10]&7)+1))
    duration=None;delays=[];loop=None
    def sub(pos):
        blocks=[]
        while data[pos]:
            length=data[pos];pos+=1;blocks.append(data[pos:pos+length]);pos+=length
        return pos+1,blocks
    while data[pos]!=0x3b:
        tag=data[pos];pos+=1
        if tag==0x21:
            label=data[pos];pos+=1
            if label==0xf9:
                assert data[pos]==4
                duration=struct.unpack_from('<H',data,pos+2)[0]*10
            pos,blocks=sub(pos)
            if label==0xff and blocks and blocks[0] in (b'NETSCAPE2.0',b'ANIMEXTS1.0') and len(blocks)>1:
                loop=struct.unpack_from('<H',blocks[1],1)[0]
        elif tag==0x2c:
            flag=data[pos+8];pos+=9
            if flag&128:pos+=3*(2**((flag&7)+1))
            pos+=1;pos,_=sub(pos);delays.append(duration);duration=None
        else:raise ValueError(('bad gif block',tag))
    return delays,loop,False
def webp_metadata(data):
    pos=12;delays=[];loop=None
    while pos+8<=len(data):
        name=data[pos:pos+4];length=struct.unpack_from('<I',data,pos+4)[0];part=data[pos+8:pos+8+length]
        if name==b'ANIM':loop=struct.unpack_from('<H',part,4)[0]
        if name==b'ANMF':delays.append(int.from_bytes(part[12:15],'little'))
        pos+=8+length+(length&1)
    return delays,loop,False
def apng_metadata(data):
    pos=8;delays=[];loop=None;poster=False;seen=False;has_animation=False
    while pos+12<=len(data):
        length=struct.unpack_from('!I',data,pos)[0];name=data[pos+4:pos+8];part=data[pos+8:pos+8+length]
        if name==b'acTL':has_animation=True;loop=struct.unpack_from('!I',part,4)[0]
        if name==b'fcTL':seen=True;num,den=struct.unpack_from('!2H',part,20);delays.append(num*1000/(den or 100))
        if name==b'IDAT' and has_animation and not seen:poster=True
        pos+=12+length
    return ([None]+delays if poster else delays),loop,poster

rows=[]
for r in sources:
    p=root/r['file'];data=p.read_bytes()
    with Image.open(p) as im:
        fmt=im.format;w,h=im.size;n=im.n_frames
        if fmt=='GIF':delays,loop,poster=gif_metadata(data)
        elif fmt=='WEBP':delays,loop,poster=webp_metadata(data)
        elif fmt=='PNG':delays,loop,poster=apng_metadata(data)
        else:raise ValueError(fmt)
        container=fmt=='PNG' and bool(delays)
        wanted=[0] if r['kind']=='still' or fmt=='PNG' else sorted(set([0,1,min(3,n-1),min(7,n-1)])) if n>1 else [0]
        assert w*h*(max(wanted)+1)<=32_000_000,(p,w,h,wanted)
        if fmt=='PNG' and not poster:wanted_ref=min(n,4) if container else 1
        elif poster:wanted_ref=0
        else:wanted_ref=max(wanted)+1
        refs={}
        if wanted_ref:
            if fmt=='WEBP':
                cmd=['magick',str(p)+f'[0-{wanted_ref-1}]','-coalesce','-depth','8','rgba:-']
            elif fmt=='GIF' or container:
                cmd=['ffmpeg','-v','error','-threads','1','-ignore_loop','1','-i',str(p),'-frames:v',str(wanted_ref),'-fps_mode','passthrough','-f','rawvideo','-pix_fmt','rgba','-']
            else:cmd=['ffmpeg','-v','error','-threads','1','-i',str(p),'-frames:v','1','-f','rawvideo','-pix_fmt','rgba','-']
            result=subprocess.run(cmd,capture_output=True,timeout=120,check=True)
            assert len(result.stdout)==w*h*4*wanted_ref,(p,len(result.stdout),wanted_ref)
            arrays=np.frombuffer(result.stdout,dtype=np.uint8).reshape(wanted_ref,h,w,4)
            for i,a in enumerate(arrays):refs[i]=matte(a)
        if poster:refs[0]=matte(np.full((h,w,4),(20,20,200,255),np.uint8))
        records=[]
        for i in wanted:
            a=refs[i]
            if r['id']=='webp-document':
                assert np.array_equal(a,matte(np.asarray(frames[i].convert('RGBA'))))
            if r['id']=='webp-alpha':
                assert np.array_equal(a,matte(np.asarray(partial[i].convert('RGBA'))))
            ref=dest/f"{r['id']}-ref-{i}.png";Image.fromarray(a).save(ref)
            box=[round(w*.1),round(h*.2),round(w*.6),round(h*.8)]
            crop=dest/f"{r['id']}-ref-crop-{i}.png";Image.fromarray(a[box[1]:box[3],box[0]:box[2]]).save(crop)
            records.append(dict(index=i,pixel_sha256=pixels(a),reference=str(ref.relative_to(root)),crop_reference=str(crop.relative_to(root)),crop_box=box,
                                duration_ms=delays[i] if i<len(delays) else None))
        rows.append({**r,'format':fmt,'size':[w,h],'decoder_observed_count':n,'container_frame_count':len(delays) if delays else 1,
                     'apng_container':container,'poster':poster,'loop_field':loop,'frames':records})
(root/'manifest.json').write_text(json.dumps(rows,indent=2)+'\n')
print(len(rows),'source groups,',sum(len(r['frames']) for r in rows),'selected frame cases')
