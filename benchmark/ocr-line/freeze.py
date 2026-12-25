"""Select source-disjoint known single-line regions, without running OCR."""
import hashlib,json,sys
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from download import SOURCES
from random import Random
src=Path(sys.argv[1]);dst=Path(sys.argv[2]);dst.mkdir(parents=True,exist_ok=True)
# Coordinates on explicitly recorded inspection view, mapped to original pixels.
# Each crop contains one visible line, or deliberately no text.
S={
'writer.png':[(429,2,650,20,'Lorem ipsum.odt - LibreOffice Writer'),(7,25,33,42,'File'),(41,25,68,42,'Edit'),(259,25,292,42,'Tools'),(151,91,220,111,'Heading'),(10,731,84,750,'Page 1 / 1'),(1023,732,1067,750,'100%'),(380,193,580,223,'')],
'gimp.png':[(56,407,144,425,'Linear histogram'),(56,430,167,448,'Logarithmic histogram'),(36,457,125,473,'Sample average'),(995,123,1044,142,'Opacity'),(1173,123,1202,144,'100.0'),(1013,432,1055,455,'Brushes'),(995,585,1041,610,'Spacing'),(400,156,600,193,'')],
'inkscape.png':[(1026,101,1085,119,'Fill and Stroke'),(1032,134,1081,150,'Stroke paint'),(1115,134,1173,150,'Stroke style'),(989,215,1042,236,'Color Wheel'),(958,194,998,210,'Flat color'),(960,652,1004,668,'Blur (%)'),(960,676,1015,696,'Opacity (%)'),(182,236,350,260,'')],
'noaa.png':[(54,322,96,341,'2000'),(184,322,225,341,'2005'),(316,322,357,341,'2010'),(447,322,488,341,'2015'),(577,322,619,341,'2020'),(56,347,238,361,'NOAA Global Monitoring Laboratory'),(55,362,117,376,'Aug 5, 2022'),(42,91,68,110,'1.2'),(161,119,213,142,'')],
'telegram.jpg':[(57,179,167,201,'VOL. 10, NO. 31.'),(466,175,914,197,'SAN LUIS OBISPO, CALIFORNIA, THURSDAY, SEPTEMBER 30, 1909.'),(1209,177,1390,201,'FIFTY CENTS PER MONTH'),(32,221,409,286,'SAN MIGUEL CELEBRATED'),(106,291,444,352,'112TH ANNIVERSARY OF'),(140,356,477,418,'FOUNDING OF MISSION'),(116,598,408,650,'PATRIOTIC SENTIMENTS'),(267,113,440,141,'')],
'nutrition.jpg':[(928,786,1043,844,'2065045'),(652,410,722,451,'28g'),(766,447,825,486,'19g'),(879,399,952,447,'94%'),(1056,283,1140,329,'400mg'),(1068,436,1121,474,'26g'),(1037,496,1077,524,'5g'),(480,725,662,748,'')],
'nps.jpg':[(430,221,720,273,'RAINFOREST'),(477,278,675,323,'BEAUTY'),(441,330,708,379,'IS FRAGILE'),(439,398,712,461,'PLEASE!'),(379,482,760,536,'STAY ON TRAILS'),(460,578,685,623,'CAMP IN'),(398,630,722,677,'ESTABLISHED'),(426,686,712,730,'SITES ONLY'),(830,365,1030,413,'')],
'stpauls.jpg':[(5,0,201,16,"St. Paul's Episcopal Church, Norfolk, Va."),(265,166,400,198,'')],
}
data=[]
for filename,entries in S.items():
 im=Image.open(src/filename);view=im.copy();view.thumbnail((1400,950)); name,lic=SOURCES[filename];sha=hashlib.sha256((src/filename).read_bytes()).hexdigest()
 for i,(x0,y0,x1,y1,truth) in enumerate(entries):
  box=[round(x0*im.width/view.width),round(y0*im.height/view.height),round(x1*im.width/view.width),round(y1*im.height/view.height)]
  crop=im.crop(box).convert('RGB');out=dst/f'{Path(filename).stem}-{i:02d}.png';crop.save(out)
  data.append(dict(file=out.name,kind='real',family=Path(filename).stem,source=name,license=lic,source_sha256=sha,source_size=list(im.size),view_size=list(view.size),box=box,truth=truth,sha256=hashlib.sha256(out.read_bytes()).hexdigest(),size=list(crop.size)))
font='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
rng=Random(691845)
for i,(txt,sz,bg,fg) in enumerate([('Q4 2028',10,255,0),('R7-0042',9,250,25),('28.5 mg',8,255,40),('STATUS READY',11,28,230),('3.14%',12,242,100),('VOLTAGE 12.9',10,170,120),('mW 0.08',9,240,172),('Batch L100',8,240,30),('A1Z8I0',10,225,40),('Total 903.07',12,255,0),('Alpha 7',10,70,100),('ID 2801',8,80,155),('',10,255,0),('',10,140,0),('',10,245,230),('',10,28,60)]):
 im=Image.new('L',(130,24),bg);d=ImageDraw.Draw(im)
 if txt: d.text((4,3),txt,font=ImageFont.truetype(font,sz),fill=fg)
 elif i==13: im.putdata([max(0,min(255,bg+rng.randrange(-45,46))) for _ in range(im.width*im.height)])
 elif i==14: d.line((3,10,126,10),fill=fg,width=2);d.rectangle((15,4,23,13),outline=fg)
 elif i==15:
  for k in range(8):
   x=rng.randrange(5,125);d.ellipse((x,6,x+4,13),fill=fg)
 out=dst/f'synth-{i:02d}.png';im.convert('RGB').save(out);data.append(dict(file=out.name,kind='synthetic',family='controlled',truth=txt,sha256=hashlib.sha256(out.read_bytes()).hexdigest(),size=list(im.size)))
Path(__file__).with_name('freeze.json').write_text(json.dumps(data,indent=2)+'\n')
