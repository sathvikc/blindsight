"""Prepare source-authored rasters and manual geometry; never call a matcher."""
import sys,json,hashlib,io
from pathlib import Path
from PIL import Image,ImageDraw
from download import SOURCES
src=Path(sys.argv[1]);dst=Path(sys.argv[2]);dst.mkdir(parents=True,exist_ok=True)
cases=[]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def source(file,max_side=None):
 p=src/file
 if p.suffix=='.svg':
  r=p.with_suffix('.png');im=Image.open(r);render='Inkscape export width 500, white background'
 else:r=p;im=Image.open(p);render=None
 original=list(im.size)
 if 'A' in im.getbands():
  canvas=Image.new('RGBA',im.size,'white');canvas.alpha_composite(im.convert('RGBA'));im=canvas.convert('RGB');alpha='white composite'
 else:im=im.convert('RGB');alpha=None
 if max_side:im.thumbnail((max_side,max_side),Image.Resampling.LANCZOS)
 if file=='background.jpg':name='Big Bend National Park PB112611.jpg';lic='NPS public domain'
 else:name,lic=SOURCES[file]
 return im,dict(file=file,source=name,license=lic,source_sha256=sha(p),raster_sha256=sha(r),render=render,alpha=alpha,original_size=original,prepared_size=list(im.size))
def save(name,family,cat,q,r,truth,srcinfo,qbox=None,expect='matches'):
 qp=dst/(name+'-q.png');rp=dst/(name+'-r.png');q.save(qp);r.save(rp)
 cases.append(dict(name=name,family=family,category=cat,source=srcinfo,query_box=qbox,query=qp.name,reference=rp.name,query_sha=sha(qp),reference_sha=sha(rp),query_size=list(q.size),reference_size=list(r.size),truth=truth,expect=expect))
def t(b,rotation=0,changed=False,anchor=False):
 return {'box':list(b),'rotation':rotation,'transformed':changed,'anchor':anchor}
def real(name,file,family,cat,qbox,truth,maxside=None):
 im,info=source(file,maxside);save(name,family,cat,im.crop(qbox),im,truth,info,qbox)
# Authored icon-size chart, independent artist-rendered size variants.
real('icon-person','icons.png','nuvola','ui',(141,3,205,67),[
 t((141,3,205,67),anchor=True),t((0,0,16,16),changed=True),t((16,0,40,24),changed=True),t((48,0,80,32),changed=True),t((89,2,137,50),changed=True),t((208,0,335,128),changed=True)])
real('icon-chart','icons.png','nuvola','ui',(141,132,205,196),[
 t((141,132,205,196),anchor=True),t((0,130,16,146),changed=True),t((17,130,41,154),changed=True),t((48,130,80,162),changed=True),t((90,131,138,179),changed=True),t((208,132,335,260),changed=True)])
# Distinct author/deck families; authored SVG renders, not composited positives.
real('knoll-hearts','heart-knoll.svg','knoll','card-art',(177,67,321,217),[
 t((177,67,321,217),anchor=True),t((177,280,321,430)),t((177,500,321,650),180,True),
 t((8,92,95,182),changed=True),t((406,538,493,628),180,True)])
real('gw-spades','spade-gw.svg','gw','card-art',(111,95,201,204),[
 t((111,95,201,204),anchor=True),t((299,95,389,204)),t((111,295,201,404)),t((299,295,389,404)),
 t((111,496,201,605),180,True),t((299,496,389,605),180,True),t((15,115,80,194),changed=True),t((420,505,485,584),180,True)])
real('cburnett-hearts','heart-cburnett.svg','cburnett','card-art',(192,55,305,180),[
 t((192,55,305,180),anchor=True),t((194,255,307,380)),t((191,453,304,578),180,True),
 t((29,104,79,159),changed=True),t((419,472,469,527),180,True)])
real('openclipart-hearts','tangram.svg','openclipart','card-art',(216,156,282,237),[
 t((216,156,282,237),anchor=True),t((218,305,284,386)),t((214,435,280,516),180,True),
 t((18,168,130,301),changed=True),t((369,375,477,506),180,True)])
# Whole-image downsampling of the historical scan only, retaining native layout.
real('historical-print','heart-scan.jpg','french1850','scan',(107,55,258,241),[
 t((107,55,258,241),anchor=True),t((488,54,639,240)),t((111,864,262,1050)),t((497,862,648,1048)),
 t((52,113,98,162),changed=True)],1100)
real('printed-spades','spade-scan.jpg','museum','scan',(49,51,107,132),[
 t((49,51,107,132),anchor=True),t((106,51,164,132)),t((164,51,222,132)),
 t((49,133,107,214)),t((106,133,164,214)),t((164,133,222,214)),
 t((49,212,107,293),180,True),t((106,212,164,293),180,True),t((164,212,222,293),180,True),
 t((49,293,107,374),180,True),t((106,293,164,374),180,True),t((164,293,222,374),180,True),
 t((21,72,51,105),changed=True),t((219,317,249,352),180,True)])
# Real schematic symbol rotations; full local context and line connection differ.
real('diagonal-diodes','diodebridge.png','roo72','diagram',(96,22,136,63),[
 t((96,22,136,63),anchor=True),t((155,22,196,62),270,True),
 t((96,86,137,126),90,True),t((155,86,195,127),180,True)])
real('intersection-turn-marking','intersection.png','padleckas','diagram',(92,175,141,206),[
 t((92,175,141,206),anchor=True),t((390,175,439,206),180,True)])
# Real cross-source negative, not a challenge based on a modified same-source image.
im,inf=source('heart-knoll.svg');r,ri=source('spade-gw.svg');save('different-color-symbol','cross-card','negative',im.crop((177,67,321,217)),r,[],{'query':inf,'reference':ri},(177,67,321,217),'no_match')
im,inf=source('icons.png');r,ri=source('intersection.png');save('ui-vs-road','cross-diagram','negative',im.crop((141,3,205,67)),r,[],{'query':inf,'reference':ri},(141,3,205,67),'no_match')
# Controlled independently resampled opaque crops over a real background.
bg,bginfo=source('background.jpg',700)
q,qi=source('icons.png');q=q.crop((141,3,205,67))
positions=[(30,40,.5,90),(170,60,1,180),(320,20,1.5,270),(500,100,.75,0),(55,260,1.25,90),(300,280,2,180)]
def transformed(im,s,angle):
 im=im.resize((round(im.width*s),round(im.height*s)),Image.Resampling.LANCZOS)
 if angle:im=im.rotate(-angle,expand=True)
 return im
def composite(name,q,positions,bg,info,noise=False):
 r=bg.copy();truth=[]
 for x,y,s,angle in positions:
  p=transformed(q,s,angle);r.paste(p,(x,y));truth.append(t((x,y,x+p.width,y+p.height),angle,True))
 # Altered recolor and partial occlusion are negatives.
 bad=transformed(q,.6,180);d=ImageDraw.Draw(bad);d.rectangle((0,0,bad.width//2,bad.height//2),fill='black');r.paste(bad,(620,15))
 if noise:
  truth.append(t((290,150,346,206),anchor=True))
  b=io.BytesIO();r.save(b,format='JPEG',quality=96,subsampling=0);b.seek(0);r=Image.open(b).convert('RGB')
 save(name,name,'controlled',q,r,truth,info)
composite('photo-composite',q,positions,bg,{'query':qi,'background':bginfo})
# Independent textured control query from actual photograph against same transformed
# placements, not an artificially drawn marker.
q2=bg.crop((290,150,346,206))
composite('photo-composite-jpeg',q2,positions,bg,{'query':bginfo,'background':bginfo},True)
# Nonmatching arbitrary angle (not supported by this finite quarter-turn scope).
r=bg.copy();r.paste(transformed(q,1.25,35),(160,120))
save('unsupported-angle', 'controls','controlled',q,r,[],bginfo,expect='no_match')
save('flat','controls','controlled',Image.new('RGB',(40,40),'white'),bg,[],bginfo,expect='abstain')
# Repeated stripe tile creates overlapping indistinguishable placements.
tile=Image.new('RGB',(8,20),'white');ImageDraw.Draw(tile).rectangle((1,2,4,17),fill='black')
q=Image.new('RGB',(24,20));r=Image.new('RGB',(72,20))
for x in range(0,24,8):q.paste(tile,(x,0))
for x in range(0,72,8):r.paste(tile,(x,0))
save('overlap','controls','controlled',q,r,[],None,expect='abstain')
Path(__file__).with_name('freeze.json').write_text(json.dumps(cases,indent=2)+'\n')
