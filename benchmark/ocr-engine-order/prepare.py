"""Freeze source-disjoint actual images and independent ordered zones."""
from pathlib import Path
import hashlib,json,subprocess,sys,xml.etree.ElementTree as E
from PIL import Image,ImageDraw,ImageFont

root=Path(sys.argv[1]).resolve(); out=root/"prepared";out.mkdir(exist_ok=True)
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
rows=[]
def rect(b):
 x,y,a,c=b;return [[x,y],[a,y],[a,c],[x,c]]
def pdf(id,source,page,family,kind,url,license,boxes,anchors,crop=None,rationale=""):
 original=root/(source+".pdf"); dest=out/(id+".png")
 subprocess.run(["pdftoppm","-r","180","-png","-f",str(page),"-l",str(page),"-singlefile",str(original),str(dest.with_suffix(""))],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 im=Image.open(dest);w,h=im.size
 if crop:
  c=[round(crop[0]*w),round(crop[1]*h),round(crop[2]*w),round(crop[3]*h)]
  im=im.crop(c);im.save(dest)
  polygons=[[[ (x*w-c[0])/(c[2]-c[0]), (y*h-c[1])/(c[3]-c[1]) ] for x,y in rect(b)] for b in boxes]
 else: c=None;polygons=[rect(b) for b in boxes]
 rows.append(dict(id=id,file=str(dest.relative_to(root)),source_file=original.name,source_sha256=sha(original),image_sha256=sha(dest),source=url,license=license,page=page,family=family,kind=kind,regions=polygons,anchors=anchors,crop_pixels=c,render_dpi=180,rationale=rationale))
pdf("mmwr-3","mmwr",3,"CDC MMWR","positive","https://stacks.cdc.gov/view/cdc/182507/cdc_182507_DS1.pdf","Public domain MMWR series (https://www.cdc.gov/mmwr/about.html)",[(.05,.085,.487,.868),(.51,.085,.955,.880)],["To determine whether the severity","Prevalence of CAP-Associated Pediatric Hospitalizations","highest total number and proportion","Discussion"],rationale="Article flow: left text then right continuation; omit header/footer and footnote.")
pdf("noaa-4","noaa",4,"NOAA scanned technical memo","positive","https://repository.library.noaa.gov/view/noaa/8678/noaa_8678_DS1.pdf","US federal agency official publication, authors NOAA SEFSC; page is scanned full-page image",[(.13,.045,.506,.870),(.54,.045,.920,.920)],["REPORTED FISHING LOCATIONS IN 1998","CPUE DATA","The data summarized here are considered","SWORDFISH STOCK STATUS"],rationale="Scanned page, sequential left column then right continuation; exclude page number.")
pdf("usda-2","usda2",2,"USDA Forest Service","positive","https://research.fs.usda.gov/download/treesearch/45660.pdf","US Forest Service Research Note, public-domain agency publication",[(.04,.03,.49,.535),(.507,.03,.96,.535),(.23,.79,.80,.935)],["Monitoring Phases","Short-term Monitoring","How do treatments affect carbon storage","Source","Citation"],rationale="Left content continued at top right, then right source section and bottom citation.")
pdf("nara-4-article","nara",4,"National Archives newsletter","positive","https://www.archives.gov/files/records-mgmt/newsletter/currents/2015-october.pdf","US National Archives official government newsletter, text only article crop",[(.047,.075,.354,.401),(.368,.060,.645,.405),(.666,.067,.936,.382)],["Records Management Training Re-starts","Knowledge Area 4","We will also be offering Electronic"],crop=(.035,.060,.955,.409),rationale="One continued article only, first left heading/text then middle continuation then right final column. Unrelated image/article below excluded.")
pdf("nist-1-body","nist",1,"Journal of Research NIST","positive","https://nvlpubs.nist.gov/nistpubs/jres/108/5/j85vay.pdf","NIST Journal papers not subject to US copyright (https://www.nist.gov/nist-research-library/journal-research-nist/about-journal)",[(.123,.720,.520,.935),(.545,.720,.942,.935)],["In a previous paper","radiometers that have uncertainties","In the study reported here"],crop=(.118,.717,.945,.938),rationale="Only main Introduction body, left paragraph continues right; author metadata/abstract excluded.")
pdf("nasa-2","nasa",2,"NASA fact sheet","single","https://www.nasa.gov/wp-content/uploads/2018/08/smd_esd_english_tagged.pdf","NASA official government publication text",[],["Key Questions","Focus Areas"],rationale="Single-column control; no cross-zone order claim.")
pdf("cdc-timeline","cdc",2,"CDC educational brochure","ambiguous","https://stacks.cdc.gov/view/cdc/61506/cdc_61506_DS1.pdf","CDC public official publication",[],[],rationale="Timeline left and independent bullet sections right; no uniquely correct total order.")
pdf("nist-2-mixed","nist",2,"Journal of Research NIST","ambiguous","https://nvlpubs.nist.gov/nistpubs/jres/108/5/j85vay.pdf","NIST Journal papers not subject to US copyright",[],[],rationale="Mixed diagrams/table and text; no inferred total order.")
def static(id,file,family,kind,url,license,regions,anchors=[],extra=None):
 p=root/file
 rows.append(dict(id=id,file=file,image_sha256=sha(p),source=url,license=license,family=family,kind=kind,regions=regions,anchors=anchors,**(extra or {})))
static("wiki-sidebar","sidebar.png","Wikipedia screenshot","ambiguous","https://commons.wikimedia.org/wiki/File:Wikipedia_Main_Page_(with_sidebar).png","Wikipedia authors CC BY-SA 4.0/GFDL, interface GPL",[],extra={"rationale":"Actual screenshot with navigation and independent card panels; no single human total order."})
# New pages of the discovery book; explicit PAGE order gives independent geometry
# but source-family correlation disqualifies them from the independent gate.
ns={"p":"http://schema.primaresearch.org/PAGE/gts/pagecontent/2010-03-19"}
bhl={x["row_idx"]:x["row"] for p in root.glob("bhl-*.json") for x in json.loads(p.read_text())["rows"]}
for i in (951,952,959):
 x=bhl[i];xml=root/f"bhl-{i}.xml";page=E.parse(xml).find(".//p:Page",ns);w,h=int(page.get("imageWidth")),int(page.get("imageHeight"))
 assert Image.open(root/f"bhl-{i}.webp").size==(w,h)
 regs={}
 for z in page.findall("p:TextRegion",ns):
  pts=z.findall("p:Coords/p:Point",ns)
  if pts:regs[z.get("id")]=[[int(a.get("x"))/w,int(a.get("y"))/h] for a in pts]
 order=sorted([(int(q.get("index")),q.get("regionRef")) for q in page.findall(".//p:RegionRefIndexed",ns)])
 polygons=[regs[id] for _,id in order if id in regs]
 static(f"bhl-{i}",f"bhl-{i}.webp","BHL Reeve same-book supplement","supplement",x["image"]["src"],"IMPACT/BHL PAGE XML CC-BY 3.0; 1849 BHL scan public-domain book",polygons,extra={"xml_source":"https://huggingface.co/datasets/finebooks/bhl-impact-gt/resolve/b7bda5fac0471d6d2237360abc799c6d13559465/"+x["xml_path"],"xml_file":xml.name,"xml_sha256":sha(xml),"row_idx":i,"page_id":x["PageID"],"rationale":"Manually corrected explicit PAGE RegionRefIndexed order; same source book as discovery, not independent positive gate."})
# Public 1820 German Fraktur page with human region reading order; challenge only.
x=json.loads((root/"enp-0.json").read_text())["rows"][1]["row"]
assert Image.open(root/"enp-1.jpg").size==(x["width"],x["height"])
reg={r["id"]:r for r in x["regions"] if r["kind"]=="TextRegion"}
order=x["reading_order"]
# Dataset region references are ordered string IDs.
polygons=[[[a/x["width"],b/x["height"]] for a,b in reg[id]["polygon"]] for id in order if id in reg]
static("enp-fraktur-1","enp-1.jpg","ENP German newspaper","challenge","https://huggingface.co/datasets/biglam/europeana-newspapers-ground-truth","Historic 1820 public-domain newspaper; ENP human ground truth, Berlin State Library",polygons,extra={"page_id":x["page_id"],"dataset_revision":"c2528399ac5870c1bcecf0a6b7bfafce0dcd1b65","row_idx":1,"rationale":"German Fraktur text and complex article layout; default English Tesseract may misrecognize. Independent region order only."})
# Deterministic new authored controls. Rectangles are drawn text lanes, not
# actual engine boxes. No OCR before freeze.
font="/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf";f=ImageFont.truetype(font,23);big=ImageFont.truetype(font,30)
def synthetic(id,kind,groups,regions,anchors=[],grid=False):
 im=Image.new("RGB",(1100,800),"white");d=ImageDraw.Draw(im)
 for x,y,lines,large in groups:
  for j,line in enumerate(lines):d.text((x,y+j*(38 if large else 32)),line,font=big if large else f,fill="#111111")
 if grid:
  for y in (80,150,220,290,360):
   d.line((40,y,1060,y),fill="black",width=3)
  for x in (40,380,720,1060):d.line((x,80,x,360),fill="black",width=3)
 p=out/(id+".png");im.save(p)
 static(id,str(p.relative_to(root)),"controlled",kind,"generated by prepare.py","repo synthetic test fixture",[rect(x) for x in regions],anchors)
left=["First section begins here.","Choose the local sample.","Check each printed value.","Keep the evidence intact.","The next paragraph follows."]
right=["Second section follows.","Review the measured result.","Save the original reference.","Keep the known limits visible.","Finish the current page."]
synthetic("drawn-staggered","synthetic-positive",[(45,90,["PART ONE","Start here"],True),(45,200,left,False),(45,430,["A second paragraph","begins lower on the page.","Read the left side first."],False),(600,60,right,False),(600,345,["Continue the right column.","Check the final observation.","Complete the report."],False)],[(.03,.05,.48,.68),(.53,.04,.98,.65)],["First section begins here","Second section follows"])
synthetic("drawn-three","synthetic-positive",[(30,65,["SECTION A"],True),(30,130,["Local sample one","Record the result","Keep every token","End section A"],False),(410,45,["SECTION B"],True),(410,108,["Local sample two","Review the result","Keep every token","End section B"],False),(785,85,["SECTION C"],True),(785,150,["Local sample three","Verify the result","Keep every token","End section C"],False)],[(.01,.04,.34,.40),(.36,.03,.69,.40),(.70,.06,.995,.45)],["SECTION A","SECTION B","SECTION C"])
synthetic("drawn-full-title","synthetic-positive",[(300,25,["FIELD TEST REPORT"],True),(48,120,left,False),(48,320,["More observations","follow this first column.","Keep the exact words."],False),(610,132,right,False),(610,350,["The remaining observations","finish the second column.","End of the body."],False),(290,675,["END OF FIELD TEST"],True)],[(.20,.01,.85,.085),(.03,.13,.48,.62),(.54,.13,.98,.65),(.20,.82,.85,.91)],["FIELD TEST REPORT","END OF FIELD TEST"])
synthetic("drawn-single","single",[(60,70,["A SINGLE COLUMN"],True),(60,130,left,False),(60,425,right,False)],[],["A SINGLE COLUMN"])
synthetic("drawn-table","ambiguous",[(65,98,["CODE","ROW A","ROW B","ROW C"],False),(400,98,["AMOUNT","10.25","30.60","80.15"],False),(750,98,["STATUS","READY","WAIT","DONE"],False)],[],grid=True)
synthetic("drawn-inset","ambiguous",[(30,30,["MAIN ARTICLE"],True),(35,120,left,False),(650,90,["SIDE NOTE"],True),(650,155,right,False),(35,450,["Optional context","does not determine intent."],False)],[])
synthetic("drawn-blank","blank",[],[])
(root/"manifest.json").write_text(json.dumps(rows,indent=2,ensure_ascii=False)+"\n")
print(len(rows),"frozen confirmation inputs")
