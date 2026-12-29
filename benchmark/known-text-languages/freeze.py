"""Freeze authored literal targets before any OCR scoring."""
from pathlib import Path
import json,hashlib,re,fitz
P=Path(__file__).resolve().parent;root=P.parent
rows={x['id']:x for x in json.loads((P/'authored-source-candidates.json').read_text())}
targets={
'census-hin':['जनगणना 2020 के लिए आपकी गाइड','कागजी','प्रतिक्रिया','अनुमोदन की समय','OMB','2020'],
'census-tel':['2020 జనాభా గణనలో మీ మార్గదర్శి','పేపర్ ప్రశ్నావళికి','ఏవిధంగా సమాధానాలు చెప్పాలి','ఆమోదం ముగిసే తేదీ','OMB','2020'],
'cms-hin':['यदि आपको,','या आप जिस','उन्हें इस विषय','अपनी भाषा में','अधिकार','[insert number here]'],
'cms-tel':['మీకు లేదా ఎవరైనా','ఏ ఖర్చు లేకుండా','సమాచారం','మీకు మీ','Tagline for Notices:','[insert number here]'],
'cms-ara':['إن كان لديك','المساعدة والمعلومات','بلغتك من دون','مع مترجم','Tagline for Notices:','التواريخ الهامة'],
'cdc-spa':['¡Lávate','manos!','manos se vean','tener microbios','limpias pueden','asquerosos!'],
'irs-spa':['Declaración de Impuestos de los EE. UU.','sobre los Ingresos Personales','No escriba ni engrape','Zona de combate','Número de Seguro Social','Department of the Treasury—Internal Revenue Service'],
'cdc-ara':['تحتوي على جراثيم','لزجة!','الصابون','اشطف','جفف','اغسل'],
}
# Remove source extraction formatting controls only; never normalize OCR outputs.
bidi=re.compile('[\u202a-\u202e\u2066-\u2069\u200e\u200f]')
def count(t,q):
 z=q.split();return sum(sum(a[i:i+len(z)]==z for i in range(len(a)-len(z)+1)) for a in [bidi.sub('',line).split() for line in t.splitlines()])
freeze=[]
for id,qs in targets.items():
 x=rows[id];clip=fitz.Rect(x['clip_pdf_points']);d=fitz.open(P/'inputs'/x['pdf']);page=d[x['page']-1]
 entries=[]
 for q in qs+['ZzyzxQ9']:
  a=count(x['mupdf_text'],q);b=count(x['poppler_text'],q);assert a==b and (a>0 if q!='ZzyzxQ9' else a==0),(id,q,a,b)
  boxes=[]
  for r in page.search_for(q):
   if clip.contains(r):
    boxes.append([round((r.x0-clip.x0)*2,4),round((r.y0-clip.y0)*2,4),round((r.x1-clip.x0)*2,4),round((r.y1-clip.y0)*2,4)])
  # Search box count can differ from exact line token count (e.g. substring
  # matching, RTL layout, glyph runs). Use only matched-number boxes as an
  # auxiliary approximate location witness; not exact OCR bounds.
  if len(boxes)!=a:boxes=None
  entries.append({'query':q,'authored_exact_count':a,'source_pdf_boxes_pixels':boxes})
 meta={k:v for k,v in x.items() if k not in ('mupdf_text','poppler_text')}
 freeze.append({**meta,'source_family':id.split('-')[0],'targets':entries})
from PIL import Image
eng=root/'blindsight/examples/ocr-engine-order/staggered-columns.png'
blank=P/'rasters/blank.png';Image.new('RGB',(600,240),'white').save(blank)
for id,path,qs in [('english',eng,[('PART ONE',1),('Start here',1),('Second section follows.',1),('ZzyzxQ9',0)]),('blank',blank,[('जनगणना',0),('తెలుగు',0),('الصابون',0),('ZzyzxQ9',0)])]:
 with Image.open(path) as im:dims=im.size
 freeze.append({'id':id,'relative_path':str(path.relative_to(root)),'raster_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'dimensions':list(dims),'intended_tesseract_language':'eng' if id=='english' else 'hin','source_family':'authored-control','targets':[{'query':q,'authored_exact_count':n,'source_pdf_boxes_pixels':None} for q,n in qs]})
(P/'freeze.json').write_text(json.dumps(freeze,indent=2,ensure_ascii=False)+'\n')
print(len(freeze),sum(len(x['targets']) for x in freeze),'positive',sum(t['authored_exact_count']>0 for x in freeze for t in x['targets']),'geometry witnesses',sum(t['source_pdf_boxes_pixels'] is not None and len(t['source_pdf_boxes_pixels'])>0 for x in freeze for t in x['targets']))
