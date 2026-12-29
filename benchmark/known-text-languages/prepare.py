"""Recreate frozen public raster inputs and independent authored source text."""
from pathlib import Path
import fitz,json,hashlib,subprocess
P=Path(__file__).resolve().parent;P.joinpath('rasters').mkdir(exist_ok=True)
sources=json.loads((P/'sources.json').read_text())
for x in sources['sources']:
 assert hashlib.sha256((P/'inputs'/x['filename']).read_bytes()).hexdigest()==x['sha256']
for x in sources['packs']:
 assert hashlib.sha256((P/'tessdata'/x['filename']).read_bytes()).hexdigest()==x['sha256']
plans=[
 ('census-hin','census-hin.pdf',1,None,'hin'),
 ('census-tel','census-tel.pdf',1,None,'tel'),
 ('census-ara','census-ara.pdf',1,None,'ara'),
 ('cms-hin','cms-taglines.pdf',8,[182,459,653,530],'hin'),
 ('cms-tel','cms-taglines.pdf',22,[182,151,654,326],'tel'),
 ('cms-ara','cms-taglines.pdf',1,[185,445,653,529],'ara'),
 ('cdc-spa','cdc-spa.pdf',1,None,'spa'),
 ('irs-spa','irs-spa.pdf',1,None,'spa'),
 ('cdc-ara','cdc-ara.pdf',1,None,'ara')]
rows=[]
for id,name,page,clip,lang in plans:
 d=fitz.open(P/'inputs'/name);r=d[page-1];clip=fitz.Rect(clip) if clip else r.rect
 pix=r.get_pixmap(matrix=fitz.Matrix(2,2),clip=clip,alpha=False)
 path=P/'rasters'/f'{id}.png';pix.save(path)
 t=r.get_text(clip=clip)
 args=['pdftotext','-f',str(page),'-l',str(page),'-r','144','-layout','-x',str(round(clip.x0*2)),'-y',str(round(clip.y0*2)),'-W',str(round(clip.width*2)),'-H',str(round(clip.height*2)),str(P/'inputs'/name),'-']
 if id=='cdc-ara':args=['pdftotext','-f','1','-l','1','-layout',str(P/'inputs'/name),'-']
 pop=subprocess.check_output(args,text=True,stderr=subprocess.DEVNULL)
 rows.append({'id':id,'pdf':name,'page':page,'clip_pdf_points':list(clip),'intended_tesseract_language':lang,'pdf_sha256':hashlib.sha256((P/'inputs'/name).read_bytes()).hexdigest(),'relative_path':str(path.relative_to(P.parent)),'raster_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'dimensions':[pix.width,pix.height],'mupdf_text':t,'poppler_text':pop})
(P/'authored-source-candidates.json').write_text(json.dumps(rows,indent=2,ensure_ascii=False)+'\n')
