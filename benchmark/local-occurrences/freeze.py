"""Freeze manual occurrence coordinates before any matcher runs."""
from pathlib import Path
import sys,hashlib,json
from PIL import Image,ImageDraw
from download import SOURCES
src=Path(sys.argv[1]);out=Path(sys.argv[2]);out.mkdir(parents=True,exist_ok=True)
cases=[]
def save(name,family,category,query,reference,query_source,ref_source,truth,anchor=None,expect='matches'):
 q=out/(name+'-query.png');r=out/(name+'-ref.png');query.convert('RGB').save(q);reference.convert('RGB').save(r)
 cases.append(dict(name=name,family=family,category=category,query=q.name,reference=r.name,query_source=query_source,ref_source=ref_source,query_sha=hashlib.sha256(q.read_bytes()).hexdigest(),ref_sha=hashlib.sha256(r.read_bytes()).hexdigest(),query_size=list(query.size),reference_size=list(reference.size),truth=truth,anchor=anchor,expect=expect))
def info(filename):
 if filename=='census2020.png':source='https://www2.census.gov/programs-surveys/decennial/2020/technical-documentation/questionnaires-and-instructions/questionnaires/2020-informational-questionnaire-english_DI-Q1.pdf';lic='US federal government public domain; page 1 rendered at 144 DPI'
 else:source,lic=SOURCES[filename]
 return dict(file=filename,source=source,license=lic,sha256=hashlib.sha256((src/filename).read_bytes()).hexdigest())
def real(name,file,category,qbox,targets,refbox=None,queryfile=None,expect='matches',family=None):
 # Target boxes are defined by manual top-lefts with the query dimensions.
 qfile=queryfile or file;qi=Image.open(src/qfile);ri=Image.open(src/file);q=qi.crop(qbox)
 origin=(refbox[0],refbox[1]) if refbox else (0,0)
 r=ri.crop(refbox) if refbox else ri
 truth=[[x-origin[0],y-origin[1],x-origin[0]+q.width,y-origin[1]+q.height] for x,y in targets]
 anchor=None
 if qfile==file and (qbox[0],qbox[1]) in targets:anchor=[qbox[0]-origin[0],qbox[1]-origin[1],qbox[2]-origin[0],qbox[3]-origin[1]]
 save(name,family or Path(file).stem,category,q,r,info(qfile)|{'box':qbox},info(file)|{'box':refbox},truth,anchor,expect)
# Same motif on white background, partial icons at bottom not full patches.
real('nautilus-blue','nautilus.png','ui',[374,164,419,212],[(374,164),(684,164),(529,253),(684,253),(219,330),(374,330),(529,330),(684,330),(219,407),(529,407),(374,484),(529,484),(684,484)])
# Queries differ by internal glyph, even though folder shape is nearly identical.
real('dolphin-document','dolphin.png','ui',[519,147,641,255],[(519,147)])
# The same small folder tab patch (not the whole folder) repeats.
real('dolphin-tab','dolphin.png','ui',[519,147,641,184],[(519,147),(685,147),(851,147),(353,307),(519,307),(685,307),(851,307)])
# Filled status squares; the selected row differs outside the cropped border.
real('synaptic-filled','synaptic.png','ui',[210,149,224,163],[(210,149),(210,170),(210,191),(210,212),(210,233),(210,254),(210,275)])
real('synaptic-empty','synaptic.png','ui',[210,296,224,310],[(210,296),(210,317)])
# Match the actual patch, including its green/yellow board background.
real('chess-black-pawn-green','chess.png','game',[19,220,78,296],[(19,220),(547,220),(195,396)])
real('chess-white-pawn-green','chess.png','game',[283,484,342,560],[(283,484),(459,484),(195,572),(107,660),(635,660),(371,396)])
# The yellow square has a visually same black pawn but a different background.
real('chess-different-background','chess.png','game',[19,220,78,296],[],refbox=[93,213,180,300],expect='no_match')
# Repeated actual diagram icons, different icons are distractors.
real('network-keyboard','network.png','diagram',[21,318,67,341],[(21,318),(125,318),(223,318),(320,318),(410,318),(514,318)])
real('network-document-monitor','network.png','diagram',[7,275,53,319],[(7,275),(396,275)])
real('network-gear-monitor','network.png','diagram',[111,275,157,319],[(111,275),(500,275)])
real('tree-tower','tree.png','diagram',[8,116,74,253],[(8,116)])
real('net-phone','net.jpg','diagram',[539,345,569,371],[(539,345),(436,399)])
# Scanned paper black-square graphic, not all circles, no semantic form claims.
real('census1990-square','census.png','document',[305,212,320,228],[(305,212),(462,212),(300,340),(457,340),(323,486),(475,486),(327,609)])
# Actual PDF raster. Coordinates manually inspected on thumbnail 1025x1584;
# convert to original pixels using the exact displayed dimensions.
im=Image.open(src/'census2020.png')
def scale(x,y):return (round(x*im.width/1025),round(y*im.height/1584))
x0,y0=scale(557,885);x1,y1=scale(574,902)
real('census2020-checkbox','census2020.png','document',[x0,y0,x1,y1],[scale(557,y) for y in (885,913,937,960,983,1029,1062,1090,1114)])
# New-source no-match and small partial distractors.
real('different-ui','dolphin.png','ui',[374,164,419,212],[],queryfile='nautilus.png',expect='no_match',family='cross-ui')
real('diagram-no-match','tree.png','diagram',[21,318,67,341],[],queryfile='network.png',expect='no_match',family='cross-diagram')
# Controlled fixed copies; variation is known, not used to adjust thresholds.
def synth(name,query,reference,truth,expect='matches'):
 save(name,name,'synthetic',query,reference,None,None,truth,None,expect)
q=Image.new('RGB',(42,34),(245,245,245));d=ImageDraw.Draw(q);d.rounded_rectangle((3,3,38,30),radius=5,fill=(48,90,155));d.ellipse((10,7,19,16),fill=(252,201,70));d.polygon([(5,26),(20,15),(28,24),(36,14),(36,27)],fill=(230,230,240));d.line((24,6,33,9),fill=(0,0,0),width=2)
r=Image.new('RGB',(350,210),(245,245,245));truth=[]
for pos in [(12,17),(110,14),(205,20),(56,116),(250,135)]:
 r.paste(q,pos);x,y=pos;truth.append([x,y,x+q.width,y+q.height])
# Distinct inner mark changed, recolor, resized, and occluded.
m=q.copy();ImageDraw.Draw(m).rectangle((8,6,21,17),fill=(48,90,155));r.paste(m,(305,8))
m=Image.new('RGB',q.size);m.putdata([(b,g,z) for z,g,b in q.getdata()]);r.paste(m,(160,67))
m=q.resize((52,42));r.paste(m,(85,67))
m=q.copy();ImageDraw.Draw(m).rectangle((0,0,16,33),fill=(245,245,245));r.paste(m,(210,76))
synth('varied-distractors',q,r,truth)
# Realistic small change in encoding, independently applied to complete raster.
import io
b=io.BytesIO();r.save(b,format='JPEG',quality=96,subsampling=0);b.seek(0)
synth('jpeg-96',q,Image.open(b).convert('RGB'),truth)
# Four different-looking references: no true match.
r2=Image.new('RGB',(200,120),(245,245,245))
r2.paste(q.resize((55,45)),(3,3));r2.paste(q.transpose(Image.Transpose.ROTATE_90),(70,10));r2.paste(m,(125,7))
synth('transform-no-match',q,r2,[],'no_match')
synth('flat-no-information',Image.new('RGB',(20,20),'white'),Image.new('RGB',(150,100),'white'),[],'abstain')
# An overlapping exact repeat: no defensible distinct occurrence count.
tile=Image.new('RGB',(8,20),'white');dd=ImageDraw.Draw(tile);dd.rectangle((1,2,4,17),fill='black');qq=Image.new('RGB',(24,20))
for x in (0,8,16):qq.paste(tile,(x,0))
rr=Image.new('RGB',(72,20))
for x in range(0,72,8):rr.paste(tile,(x,0))
synth('overlap-repeat',qq,rr,[],'abstain')
# Return all exact loci absent over-cap response, cap explicitly prevents a misleading partial.
rr=Image.new('RGB',(1000,700),(245,245,245))
for y in range(0,650,40):
 for x in range(0,960,48):rr.paste(q,(x,y))
synth('too-many',q,rr,[],'abstain')
Path(__file__).with_name('freeze.json').write_text(json.dumps(cases,indent=2)+'\n')
