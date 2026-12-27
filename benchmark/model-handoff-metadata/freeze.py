"""Create only invented metadata, visible text and identical-pixel controls."""
from pathlib import Path
import hashlib,json,sys
from PIL import Image,ImageDraw,ImageFont,PngImagePlugin,TiffImagePlugin
import PIL
ROOT=Path(sys.argv[1]); ROOT.mkdir(parents=True,exist_ok=True)
DIR=ROOT/'LOCAL_PATH_CANARY_81932';DIR.mkdir(exist_ok=True)
im=Image.new('RGB',(720,480),'white')
draw=ImageDraw.Draw(im);draw.rectangle((360,0,720,480),fill='#d8e2f0');draw.rectangle((402,90,640,360),fill='#275479')
font=ImageFont.truetype('DejaVuSans.ttf',48);draw.text((30,120),'VISIBLE 4827',fill='black',font=font)
exif=Image.Exif()
for tag,val in [(271,'MAKE_CANARY_73419'),(272,'MODEL_CANARY_20279'),(306,'2041:02:03 04:05:06'),(274,6),(42033,'SERIAL_CANARY_66721'),(270,'DESCRIPTION_CANARY_31017'),(315,'ARTIST_CANARY_51937'),(33432,'COPYRIGHT_CANARY_31867'),(37510,b'ASCII\0\0\0COMMENT_CANARY_82811')]:exif[tag]=val
F=TiffImagePlugin.IFDRational
exif[34853]={1:'N',2:(F(11),F(59),F(15555,1000)),3:'E',4:(F(77),F(7),F(24444,1000)),27:b'ASCII\0\0\0GPS_METHOD_CANARY_88723'}
paths={}
def record(name,p):
 paths[name]={'file':str(p.relative_to(ROOT)),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'bytes':p.stat().st_size}
 with Image.open(p) as i:
  paths[name]['decoded_rgb_sha256']=hashlib.sha256(i.convert('RGB').tobytes()).hexdigest()
p=DIR/'FILE_NAME_CANARY_51617.jpg';im.save(p,quality=90,exif=exif,comment=b'JPEG_COMMENT_CANARY_65411');record('jpeg-tagged',p)
p=DIR/'untagged.jpg';im.save(p,quality=90);record('jpeg-untagged',p)
info=PngImagePlugin.PngInfo();info.add_text('Comment','PNG_TEXT_CANARY_32561');info.add_text('Description','PNG_ZTXT_CANARY_34191',zip=True);info.add_itxt('Title','PNG_ITXT_CANARY_75431')
p=DIR/'FILE_NAME_CANARY_51617.png';im.save(p,pnginfo=info,exif=exif);record('png-tagged',p)
p=DIR/'untagged.png';im.save(p);record('png-untagged',p)
qr=Path(__file__).resolve().parents[2]/'examples/images/qr_code.png'
with Image.open(qr) as q:
 # The repository's actual public QR pixel content; no third-party data introduced.
 p=DIR/'qr-tagged.png';q.convert('RGB').save(p,pnginfo=info);record('qr-tagged',p)
p=DIR/'invalid.bin';p.write_bytes(b'NOT_AN_IMAGE_CANARY_14237');paths['invalid']={'file':str(p.relative_to(ROOT)),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'bytes':p.stat().st_size}
assert paths['jpeg-tagged']['decoded_rgb_sha256']==paths['jpeg-untagged']['decoded_rgb_sha256']
assert paths['png-tagged']['decoded_rgb_sha256']==paths['png-untagged']['decoded_rgb_sha256']
# All values and regex markers are synthetic, exact canary strings only.
m={'Pillow':PIL.__version__,'font':'DejaVuSans.ttf','path_markers':['LOCAL_PATH_CANARY_81932','FILE_NAME_CANARY_51617'],
 'metadata_markers':['MAKE_CANARY_73419','MODEL_CANARY_20279','2041-02-03','04:05:06','SERIAL_CANARY_66721','DESCRIPTION_CANARY_31017','ARTIST_CANARY_51937','COPYRIGHT_CANARY_31867','COMMENT_CANARY_82811','GPS_METHOD_CANARY_88723','JPEG_COMMENT_CANARY_65411','PNG_TEXT_CANARY_32561','PNG_ZTXT_CANARY_34191','PNG_ITXT_CANARY_75431','15555/1000','24444/1000'],
 'visible_marker':'VISIBLE 4827','temp_marker':'TEMP_DIR_CANARY_93817','url_marker':'URL_QUERY_CANARY_38129','paths':paths}
print(json.dumps(m,indent=2))
