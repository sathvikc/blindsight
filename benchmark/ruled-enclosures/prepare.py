"""Freeze visible ruled rectangle truth independently of any detector."""
import argparse,hashlib,io,json
from pathlib import Path
import fitz
from PIL import Image,ImageDraw,ImageFont

SOURCES={
'wh347.pdf':('https://beta.dol.gov/system/files/media/forms-posters/forms/WH-347.pdf','DOL','Blank WH-347 wage and hour table, page1'),
'osha.pdf':('https://www.osha.gov/sites/default/files/OSHA-RK-Forms-Package.pdf','DOL','Blank OSHA Form 300 p7, partially ruled controls negative'),
'census.pdf':('https://www2.census.gov/library/publications/1989/decennial/200-years-census-taking.pdf','Census','1989 history, reproduced blank 1940 schedule p73 (native historical bitonal scan)'),
'cms.pdf':('https://www.cms.gov/files/document/determine-508-compliancepdf','HHS','CMS Section 508 Compliance p18, authored demonstration table'),
'nlm.pdf':('https://www.nlm.nih.gov/oet/ed/cidi/Accessible_Word_PPT_PDF_Documents.pdf','HHS','NLM accessible documents p19, native embedded historical table screenshot'),
'blm.pdf':('https://www.blm.gov/sites/blm.gov/files/uploads/Media_Library_BLM_Policy_Handbook_H-1297-1.pdf','Interior','BLM Section508 handbook p92, native embedded instructional table only'),
'epa.pdf':('https://www.epa.gov/system/files/documents/2023-08/sample-chain-custody-form.pdf','EPA','Blank chain-of-custody operational form, p1'),
'epa-simple.pdf':('https://www.epa.gov/system/files/documents/2024-04/pams-qapp-r1-may-2023.pdf','EPA','PAMS QAPP report p124, embedded blank sample transfer form'),
'usda.pdf':('https://www.fsa.usda.gov/sites/default/files/2025-03/FSA-578.pdf','USDA','Blank FSA-578 acreage table, p1'),
'gsa.pdf':('https://www.gsa.gov/system/files/SF1449-21.pdf','GSA','Blank SF1449 p1 supplies/services section, open exterior edges')}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rows(xs,ys):return [[x,y,X,Y] for y,Y in zip(ys,ys[1:]) for x,X in zip(xs,xs[1:])]
def topology(boxes):
 xs=sorted(set(b[j] for b in boxes for j in (0,2)));ys=sorted(set(b[j] for b in boxes for j in (1,3)))
 cells=[dict(box_pixels=b,row=ys.index(b[1]),col=xs.index(b[0]),row_span=ys.index(b[3])-ys.index(b[1]),col_span=xs.index(b[2])-xs.index(b[0])) for b in sorted(boxes,key=lambda b:(b[1],b[0],b[3],b[2]))]
 adj=[]
 for i,a in enumerate(cells):
  x,y,X,Y=a['box_pixels']
  for j,b in enumerate(cells[i+1:],i+1):
   u,v,U,V=b['box_pixels']
   if (X==u or U==x) and min(Y,V)>max(y,v):adj.append([i,j,'x'])
   if (Y==v or V==y) and min(X,U)>max(x,u):adj.append([i,j,'y'])
 return dict(cells=cells,adjacency=adj,x_lines=xs,y_lines=ys)
def main():
 ap=argparse.ArgumentParser();ap.add_argument('sources',type=Path);ap.add_argument('cases',type=Path);ap.add_argument('manifest',type=Path);a=ap.parse_args();a.cases.mkdir(exist_ok=True,parents=True)
 m={'sources':{n:dict(url=u,family=f,description=d,sha256=sha(a.sources/n),rights='Official US federal publication; only blank or published authored table crops, no external raster redistributed') for n,(u,f,d) in SOURCES.items()},'cases':[]}
 def add(id,src,im,boxes,recipe,category='real',group_truth=True):
  p=a.cases/(id+'.png');im.save(p);t=topology(boxes) if group_truth else {'cells':[],'adjacency':[],'x_lines':[],'y_lines':[]}
  m['cases'].append(dict(id=id,source=src,category=category,size=list(im.size),sha256=sha(p),recipe=recipe,truth=t))
 def pdf(id,src,page,crop,boxes,category='real'):
  p=fitz.open(a.sources/src)[page-1];s=1000/max(p.rect.width,p.rect.height);r=p.get_pixmap(matrix=fitz.Matrix(2*s,2*s),alpha=False)
  c=[round(v*2) for v in crop];im=Image.frombytes('RGB',(r.width,r.height),r.samples).crop(c)
  q=[[round(v*2-c[i%2],3) for i,v in enumerate(b)] for b in boxes];add(id,src,im,q,dict(page=page,preview_longest=1000,crop_preview=crop,render_multiple=2),category)
 def native(id,src,page,xref,crop,boxes,preview_longest=None,category='real'):
  d=fitz.open(a.sources/src);im=Image.open(io.BytesIO(d.extract_image(xref)['image'])).convert('RGB')
  scale=max(im.size)/preview_longest if preview_longest else 1
  c=[round(v*scale) for v in crop];q=[[round(v*scale-c[i%2],3) for i,v in enumerate(b)] for b in boxes]
  add(id,src,im.crop(c),q,dict(page=page,xref=xref,preview_longest=preview_longest,crop_annotation=crop,native_crop=c),category)
 # Right payroll group: narrow columns, colored rules and true horizontal/vertical spans.
 x=[592,629,662,695,728,763,798,831,868,900,949]
 pay=rows([592,629,662,695,728,763,900,949],[232,251])
 pay+=rows([592,629,662,695,728,763],[251,355])+[[900,251,949,355],[763,251,900,280]]+rows([763,798,831,868,900],[280,355])
 pay+=rows([592,629],[355,372,391,409,427])+rows(x[1:],[355,391,427])
 pdf('payroll-right','wh347.pdf',1,[589,230,953,430],pay)
 pdf('osha-open-controls','osha.pdf',7,[592,146,985,536],[],'real-negative')
 # CMS document example: complete six-column table with a spanning title.
 pdf('cms-heading','cms.pdf',18,[154,637,670,748],[[159,641,665,671]]+rows([159,251,325,409,495,580,665],[671,690,708,725,744]))
 # Native captured table in the NLM slide, not resampled or vector-derived.
 xs=[25,181,342,451,492,533,582]
 nlm=rows([25,181,342,451,533,582],[68,93])
 years=[(93,117),(134,157),(175,198),(247,269),(336,359),(412,435),(488,511)]
 for y,Y in years:nlm+=rows([25,533,582],[y,Y])
 for ys in [[117,134],[157,175],[198,230,247],[269,286,319,336],[359,376,395,412],[435,453,470,488],[511,530,546,562]]:
  nlm+=rows(xs,ys)
 nlm+=rows([25,451,492,533,582],[562,586])
 native('nlm-years','nlm.pdf',19,62,[20,64,589,591],nlm)
 # Native BLM example screenshot crop excludes application chrome.
 native('blm-merged','blm.pdf',92,544,[108,181,626,264],[[112,185,622,199]]+rows([112,214,315,418,520,622],[199,214,229,244,259]))
 # Operational EPA header: actual grouped analyte columns, right lab group.
 x=[468,488,507,527,546,565,585,605,625,644,665,724,822]
 epa=[[468,127,488,343],[488,127,507,343],[507,127,665,150],[665,127,822,150],[665,150,822,302]]
 epa+=rows([507,527,546,565,585,605,625,644,665],[150,343])+rows([665,724,822],[302,343])+rows(x,[343,361,380,400])
 pdf('epa-lab-header','epa.pdf',1,[465,123,826,403],epa)
 # Native high-resolution embedded blank section: one spanning left cell.
 native('epa-transfer','epa-simple.pdf',124,275,[49,530,944,670],[[53,533,134,667]]+rows([134,423,546,817,940],[533,552,571,590,609,628,647,667]),1000)
 native('epa-ordinary','epa-simple.pdf',124,275,[49,79,944,456],rows([53,180,307,433,560,687,814,940],[83,144,175,206,237,267,298,329,360,390,421,452]),1000)
 # USDA crop summary, genuine merged top heading.
 xs=[363,414,465,516,567,618,670,721,772,823,874]
 usda=[[306,261,363,311],[363,261,874,274]]+rows(xs,[274,311])+rows([306]+xs,[311,329,347,365,384,402,421])
 pdf('usda-summary','usda.pdf',1,[303,258,878,424],usda)
 # GSA open exterior left/right: only four inner columns have all four boundaries.
 pdf('gsa-partial','gsa.pdf',1,[31,526,741,716],rows([108,447,503,544,618],[530,560,711]))
 # Historical genuine scan challenge: printed ink has real gaps, and a
 # nonrectangular L-shaped field near CODE is intentionally not a rectangular truth.
 scan=[[238,262,270,407],[270,262,336,314],[270,314,303,407],[303,314,336,407],[336,262,394,314],[378,374,394,407],[394,262,441,333],[394,333,441,407],[441,262,490,333],[441,333,490,407]]
 scan+=rows([238,270,303,336,378,394,441,490],[407,423])
 native('census-scan','census.pdf',73,1163,[235,258,494,426],scan,1000,'real-scan-challenge')
 # Real text-only control.
 pdf('cms-text-negative','cms.pdf',18,[106,292,671,621],[],'real-negative')
 # Controlled exact rule geometry. Draw only edges supplied by independent
 # authored cell boxes, without detector input.
 def synthetic(id,boxes,*,size=(480,380),width=2,color=(25,25,25),fill=None,erase=(),category='controlled',truth=None):
  im=Image.new('RGB',size,'white');d=ImageDraw.Draw(im)
  for n,b in enumerate(boxes):
   if fill:d.rectangle(b,fill=fill[n%len(fill)])
  for n,b in enumerate(boxes):
   d.rectangle(b,outline=color,width=width)
   if b[2]-b[0]>32 and b[3]-b[1]>20:d.text((b[0]+8,b[1]+7),f'R{n+1}',fill=(40,40,40))
  for b in erase:d.rectangle(b,fill='white')
  add(id,'controlled',im,boxes if truth is None else truth,dict(width=width,erase=list(erase)),category)
 # PIL rectangle draws inward, so shared rule sides can be two pixels thick.
 synthetic('regular',rows([40,140,230,360],[40,110,180,250]))
 merged=[[36,35,140,155],[140,35,370,95],[140,95,230,155],[230,95,370,155]]+rows([36,140,230,370],[155,220,300])
 synthetic('merged-colored',merged,width=3,color=(90,50,20),fill=[(245,225,210),(230,240,245)])
 synthetic('thick-irregular',rows([35,92,210,430],[30,78,210,330]),width=5)
 synthetic('faint',merged,width=2,color=(125,125,125))
 b=rows([40,140,230,360],[40,110,180,250]);truth=[q for q in b if q not in ([40,40,140,110],[140,40,230,110])]
 synthetic('broken-divider',b,erase=[(138,65,142,78)],truth=truth)
 synthetic('open-outer',b,erase=[(38,55,43,90)],truth=[q for q in b if q!=[40,40,140,110]])
 synthetic('one-row',rows([40,140,230,360],[40,110]),truth=[],category='controlled-negative')
 synthetic('separate-close',[[40,40,130,100],[134,40,224,100],[40,104,130,164],[134,104,224,164]],truth=[],category='controlled-negative')
 synthetic('single',[[40,40,360,250]],truth=[],category='controlled-negative')
 im=Image.new('RGB',(480,380),'white');d=ImageDraw.Draw(im)
 for y in range(40,330,40):d.line([(30,y),(440,y)],fill='black',width=2);d.text((42,y+8),'Aligned text, no closed cells',fill='black')
 add('ruled-open','controlled',im,[],{},'controlled-negative')
 im=Image.new('RGB',(480,380),'white');d=ImageDraw.Draw(im);d.line([(50,35),(50,330),(440,330)],fill='black',width=3)
 for i in range(5):d.rectangle([95+i*62,75+i*35,125+i*62,330],fill=(30,90,140))
 add('chart-axis','controlled',im,[],{},'controlled-negative')
 # Closed decorative geometry is intentionally valid, not a table classifier.
 synthetic('decorative-grid',rows([50,160,270],[50,160,270]),width=2)
 a.manifest.write_text(json.dumps(m,indent=2)+'\n')
if __name__=='__main__':main()
