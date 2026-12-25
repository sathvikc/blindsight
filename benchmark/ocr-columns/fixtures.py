"""Source-disjoint document column oracle. No OCR or candidate is used here."""
import hashlib,json,random,sys
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont

# Independent visual lane truth based on the DocLayNet Text regions, not OCR:
# bounds are normalized [left, top, right, bottom] and common body interval.
POS={
  2400: ([.088,.069,.489,.915],[.518,.069,.919,.915]),
  2201: ([.088,.068,.489,.849],[.518,.068,.919,.849]),
  1702: ([.08,.074,.491,.946],[.509,.074,.921,.946]),
  750: ([.088,.092,.491,.807],[.509,.092,.913,.807]),
  602: ([.143,.286,.496,.615],[.529,.286,.880,.615]),
}
NEG={1500:"three columns",302:"three-column report with images",600:"three columns below photo",2701:"ruled table",4801:"unruled financial tables",2102:"single-column science",1800:"single-column science with charts",3600:"manual screenshots with body captions",4501:"manual with terminal listing",3301:"single-column statutory text"}
CHALLENGE={2401:"equations within columns",2402:"graphics above short two-column body",902:"short two-column text above tables"}
WIKI={
 "scan-sewing.jpg":("https://commons.wikimedia.org/wiki/File:Sewing-Machine._-_DPLA_-_09aefb62498e28c48adb2dc793f36833_(page_3).jpg","William W. Singer / USPTO; University of North Texas Libraries via DPLA","public domain","positive",([.141,.219,.494,.861],[.508,.219,.862,.861]),"central rule"),
 "scan-booksewing.jpg":("https://commons.wikimedia.org/wiki/File:Book-Sewing_Machine._-_DPLA_-_0f5d21af30c83411da2a6971f0f088eb_(page_3).jpg","Ferdinand Sims / USPTO; University of North Texas Libraries via DPLA","public domain","negative",None,"single column"),
 "scan-sewingtable.jpg":("https://commons.wikimedia.org/wiki/File:Sewing_Machine_Table._-_DPLA_-_110d7b4509bc209df69282f7226b2304_(page_3).jpg","USPTO; University of North Texas Libraries via DPLA","public domain","challenge",None,"two extremely short columns"),
 "scan-dictionary.jpg":("https://commons.wikimedia.org/wiki/File:Dictionary_page_beginning_Que_Wellcome_L0041046.jpg","Abel Boyer; Wellcome Library, London, Wellcome Images","CC BY 4.0","negative",None,"three ruled columns"),
 "ia-politicaltextboo00inclus.jpg":("https://archive.org/download/politicaltextboo00inclus/page/n100/mode/1up","The political text-book, or encyclopedia (1859); Lincoln Financial Foundation Collection/Internet Archive","public domain","positive",([.018,.064,.446,.956],[.471,.064,.925,.956]),"two printed columns, aged paper"),
 "ia-newdictionaryspa00pine.jpg":("https://archive.org/download/newdictionaryspa00pine/page/n100/mode/1up","A new dictionary, Spanish and English and English and Spanish (1740); Boston Public Library/Internet Archive","public domain","negative",None,"three ruled columns"),
 "1857-12-07_New_York_Herald_p7.jpg":("https://commons.wikimedia.org/wiki/File:1857-12-07_New_York_Herald_p7.jpg","New York Herald, 1857; Vzeebjtf upload","public domain","negative",None,"single newspaper clipping"),
 "Newspaper_clipping_re_Moses_Hezelwood_c1868.png":("https://commons.wikimedia.org/wiki/File:Newspaper_clipping_re_Moses_Hezelwood_c1868.png","Probable Whitby Gazette, 1868; Samwilson upload","public domain","negative",None,"single aged clipping"),
 "The_Gazette_Times_front_page_(May_1,_1906).png":("https://commons.wikimedia.org/wiki/File:The_Gazette_Times_front_page_(May_1,_1906).png","The Gazette Times, 1906","public domain","negative",None,"dense multi-column newspaper with illustrations"),
 "1906_Opinion_and_Business_Newspaper_Page_-_DPLA_-_ceed97bb99a1402a8410239861935f87.jpg":("https://commons.wikimedia.org/wiki/File:1906_Opinion_and_Business_Newspaper_Page_-_DPLA_-_ceed97bb99a1402a8410239861935f87.jpg","Watauga County Public Library via DPLA","public domain","negative",None,"photographed multi-column newspaper with advertisement"),
 "Harlequin_28_June_1899_New_Orleans.jpg":("https://commons.wikimedia.org/wiki/File:Harlequin_28_June_1899_New_Orleans.jpg","New Orleans Harlequin, 1899; scan Peter R K Wagner","public domain","challenge",None,"mixed illustration and irregular columns"),
}
FONT='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
VOCAB="quiet careful river stone bright morning window open field paper garden small water winter yellow silver blue leaf clean shape paths circle trees birds system test page words learn read write map simple clear measure robust trust line text house light".split()
def hashfile(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def info(root, filename):
 im=Image.open(root/filename)
 return dict(file=filename,sha256=hashfile(root/filename),size=list(im.size))
def real(root):
 data=json.load(open(root/'candidates.json'))
 records={r['index']:r for r in data}
 out={}
 for idx in sorted(POS.keys()|NEG.keys()|CHALLENGE.keys()):
  r=records[idx];m=r['metadata'];name=f"dl-{idx}.jpg"
  a=info(root,name)
  a.update(group="public-document", source="https://huggingface.co/datasets/docling-project/DocLayNet-v1.2",revision="0daf93102e2efce76c3e11a274a5e0d0969391d3",index=idx,license="CDLA-Permissive-1.0",metadata=m,annotation_boxes=r['bboxes'],annotation_categories=r['category_id'])
  if idx in POS:a.update(kind="positive",lanes=POS[idx],note="selected continuous two-column body")
  elif idx in NEG:a.update(kind="negative",note=NEG[idx])
  else:a.update(kind="challenge",note=CHALLENGE[idx])
  out[name]=a
 for name,(source,author,license,kind,lanes,note) in WIKI.items():
  a=info(root,name);a.update(group="public-scan",source=source,author=author,license=license,kind=kind,note=note)
  if lanes:a['lanes']=lanes
  out[name]=a
 return out

def synthetic(root):
 out={}
 size=(1200,1000);w,h=size
 # Varied positive panels with unequal widths/gutters; fixed before candidate.
 variants=[
  ("positive","equal",[(70,160,570,900),(630,160,1130,900)],27,33),
  ("positive","unequal-left",[(70,155,420,905),(490,155,1130,905)],25,34),
  ("positive","unequal-right",[(70,150,710,915),(775,150,1130,915)],26,35),
  ("positive","header-footer",[(80,260,560,840),(630,260,1120,840)],26,35),
  ("positive","staggered",[(85,170,540,875),(610,205,1115,900)],25,37),
  ("positive","narrow-gutter",[(60,178,580,920),(600,178,1140,920)],25,34),
  ("positive","warm-paper",[(75,152,550,900),(630,152,1135,900)],25,34),
  ("positive","small-type",[(75,150,550,930),(620,150,1130,930)],18,26),
  ("negative","single",[(80,140,1120,900)],25,34),
  ("negative","three",[(55,150,400,900),(430,150,775,900),(805,150,1150,900)],25,34),
  ("negative","ruled-table",[],25,34),
  ("negative","unruled-table",[],25,34),
  ("negative","short-pair",[(80,260,550,410),(630,260,1120,410)],25,33),
  ("negative","panels",[],25,33),
  ("negative","crossing-full-width",[(80,150,1120,900)],25,33),
  ("negative","blank",[],25,33),
  ("negative","rotated",[(80,140,550,900),(620,140,1120,900)],25,34),
 ]
 for k,(kind,name,lanes,fs,dy) in enumerate(variants):
  rng=random.Random(9200+k);im=Image.new('RGB',size,'#f5ead2' if name=="warm-paper" else 'white');d=ImageDraw.Draw(im);font=ImageFont.truetype(FONT,fs);words=[]
  def put(x,y,text,lane):
   for word in text.split():
    b=d.textbbox((x,y),word,font=font,anchor='lt');d.text((x,y),word,font=font,fill='#252525',anchor='lt')
    words.append([lane,[round(b[0]/w,6),round(b[1]/h,6),round(b[2]/w,6),round(b[3]/h,6)]])
    x+=d.textlength(word+' ',font=font)
  for i,(l,t,r,b) in enumerate(lanes):
   for row,y in enumerate(range(t,b-fs,dy)):
    text=[]
    # Deliberate ragged line lengths, but enough words to support a body lane.
    limit=(r-l)*(rng.uniform(.77,.99) if row%6==5 else 1)
    while True:
     nxt=rng.choice(VOCAB)
     if d.textlength(' '.join(text+[nxt]),font=font)>limit:break
     text.append(nxt)
    put(l,y,' '.join(text),i if kind=="positive" else None)
  if name=="header-footer":
   put(95,80,' '.join(['header']*11),None);put(160,905,' '.join(['footer']*10),None)
  if name=="staggered":put(160,70,' '.join(['heading']*9),None)
  if name in ("ruled-table","unruled-table"):
   for y in range(200,850,50):
    for x in (100,430,760,1040):put(x,y,str(rng.randint(1000,9999)),None)
   if name=="ruled-table":
    for x in (80,400,730,1020,1160):d.line((x,180,x,865),fill='black',width=3)
    for y in range(180,880,50):d.line((80,y,1160,y),fill='black',width=3)
  if name=="panels":
   for l,r in [(75,550),(650,1125)]:
    d.rectangle((l,200,r,840),outline='#333333',width=4)
    for y in (300,520,740):put(l+30,y,'short label',None)
  if name=="rotated":
   im=im.rotate(7,resample=Image.Resampling.BICUBIC,fillcolor='white');words=[]
  file=f"synthetic-{name}.png";im.save(root/file)
  a=info(root,file);a.update(group="synthetic",kind=kind,note=name,oracle_words=words)
  if kind=="positive":
   a["lanes"]=[[round(b[0]/w,6),round(b[1]/h,6),round(b[2]/w,6),round(b[3]/h,6)] for b in lanes]
  out[file]=a
 return out

if __name__=='__main__':
 root=Path(sys.argv[1]);print(json.dumps(real(root)|synthetic(root),sort_keys=True,separators=(',',':')))
