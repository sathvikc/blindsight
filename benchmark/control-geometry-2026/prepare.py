"""Render fresh public blank examples and freeze manually labeled geometry.

No source raster is shipped. Browser truth comes only from separate DOM bounds.
"""
import argparse, hashlib, io, json
from pathlib import Path
import fitz
from PIL import Image

SOURCES={
 'aphis.pdf':('https://direct.aphis.usda.gov/sites/default/files/2026-nahms-equine-questionnaire.pdf','USDA APHIS/NASS, 2026 equine health and management blank questionnaire p1 technical functions only'),
 'safety.pdf':('https://www.cdc.gov/niosh/docs/2004-101/pdfs/safetypr.pdf','NIOSH historical scanned senior management safety survey blank page 77; actual embedded bitonal scan'),
 'gao-scan.pdf':('https://www.gao.gov/assets/fpcd-81-20.pdf','GAO 1981 Financial Disclosure Process report blank published questionnaire page 82, nonpersonal right-side procedure options only; actual scan'),
 'cms.pdf':('https://www.cms.gov/marketplace/technical-assistance-resources/cdo-organizational-maintenance-web-form-user-guide.pdf','CMS CDO organizational maintenance web form user guide p21 figure 23, original public example screenshot, no names/actual user record'),
 'va.pdf':('https://www.va.gov/Vdl/documents/VistA_GUI_Hybrids/Occupational_Health_Rec_Sys/ciss_ohrs_1_4_17_ug.pdf','VA CISS/OHRS user guide page 103 figure 38, original report configuration screenshot blank fields'),
 'govinfo.pdf':('https://www.govinfo.gov/content/pkg/GOVPUB-HE20_400-PURL-LPS80204/pdf/GOVPUB-HE20_400-PURL-LPS80204.pdf','HHS/SAMHSA public example survey instructions pages 47–48, printed control illustrations, not personal record')}

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def row(x,ys,w,h,kind='square',marked=()):
 return [dict(box=[x,y,x+w,y+h],kind=kind,state='marked' if i in marked else 'empty') for i,y in enumerate(ys)]
def main():
 ap=argparse.ArgumentParser();ap.add_argument('source',type=Path);ap.add_argument('output',type=Path);ap.add_argument('manifest',type=Path);a=ap.parse_args();a.output.mkdir(parents=True,exist_ok=True)
 manifest={'sources':{n:{'url':u,'description':d,'sha256':sha(a.source/n),'rights':'Public US federal agency publication, evaluate without redistributing source rasters'} for n,(u,d) in SOURCES.items()},'cases':[]}
 def add(id,source,im,truth,recipe,negative=False,category='public'):
  p=a.output/(id+'.png');im.save(p);manifest['cases'].append(dict(id=id,source=source,category=category,size=list(im.size),sha256=sha(p),truth=truth,negative=negative,recipe=recipe))
 def mapped(truth,crop,scale):return [{**t,'box':[round((v-crop[i%2])*scale,3) for i,v in enumerate(t['box'])]} for t in truth]
 def pdf(id,source,page,crop,truth,negative=False,scale=2):
  # Truth annotated independently on 1.5x preview; crop a 3x render unless specified.
  p=fitz.open(a.source/source)[page-1];r=p.get_pixmap(matrix=fitz.Matrix(1.5*scale,1.5*scale),alpha=False);im=Image.frombytes('RGB',(r.width,r.height),r.samples).crop(tuple(round(v*scale) for v in crop))
  add(id,source,im,mapped(truth,crop,scale),dict(page=page,crop_preview=crop,render_scale=1.5*scale),negative)
 def native(id,source,xref,crop,truth,scale=1):
  d=fitz.open(a.source/source);im=Image.open(io.BytesIO(d.extract_image(xref)['image'])).convert('RGB').crop(tuple(round(v*scale) for v in crop));add(id,source,im,mapped(truth,crop,scale),dict(xref=xref,crop_annotation_preview=crop,preview_to_native_scale=scale))
 # Technical form: both printed groups use squares (even the second single selection).
 pdf('aphis-print','aphis.pdf',1,[39,755,873,1104],row(83,[797,825,852,897],19,19)+row(517,[797,825,852,897],19,19)+row(93,[967,994,1022,1066],19,19)+row(527,[967,994,1022,1067],19,19))
 pdf('aphis-text-negative','aphis.pdf',1,[42,425,876,582],[],True)
 # Scanned institutional blank technical checklist. All sixteen outlines manually located.
 pdf('niosh-scan','safety.pdf',77,[277,233,853,857],row(296,[250,286,322,358,394,430,484,520,556,592,647,684,720,755,791,827],16,16))
 # Another independent historical actual scan; crop only unfilled procedure options.
 pdf('gao-procedure-scan','gao-scan.pdf',82,[495,191,792,496],row(513,[252,333,373,414,454],16,16))
 # Source screenshot: original native pixels. Truth annotated at half scale; preserve pale outlines and visible ink, not selected intent.
 cms=row(31,[122,213,228,244,259,275],11,11,'circle',(0,))+row(62,[137,152,168,184,199],11,11,'square',(0,3))+row(31,[373,388,403,419,434],11,11)+row(31,[532,547],11,11,'circle',(0,))+row(31,[664,679,728,743,792,807],11,11,'circle',(0,2,4))
 native('cms-ui','cms.pdf',62,[8,76,440,825],cms,2)
 # Source screenshot: original indexed-color image converted losslessly to RGB. Gray empty controls, horizontal rows and isolated circles included.
 va=row(244,[206,234,262,290,318,346,400],14,14)+row(296,[206,400],14,14)+row(387,[206],14,14)+row(469,[206],14,14)+row(381,[262,290,318,346],14,14)+row(591,[262,290,318,346],14,14)+row(351,[400],14,14)+row(398,[400],14,14)+row(452,[400],14,14)+row(244,[428],14,14,'circle')+row(402,[428],14,14,'circle')
 native('va-ui','va.pdf',334,[210,183,777,460],va)
 # Printed sample control illustrations. Two crops from one author/document are correlated.
 pdf('govinfo-circles','govinfo.pdf',47,[205,392,644,912],row(238,[431,449],13,13,'circle',(0,))+row(239,[707,728,749,770,791,812,833,854,875],13,13,'circle',(7,)))
 pdf('govinfo-squares','govinfo.pdf',48,[133,160,637,327],row(152,[201,224,246,268,290],14,14,'square',(0,)))
 pdf('govinfo-arrows-negative','govinfo.pdf',47,[151,180,801,339],[],True)
 for b in json.loads((a.output/'browser-truth.json').read_text()):
  p=a.output/(b['id']+'.png');im=Image.open(p);manifest['cases'].append(dict(id=b['id'],source='browser-controlled',category='controlled-browser',size=list(im.size),sha256=sha(p),truth=b['truth'],negative=b['negative'],recipe=dict(group=b['group'],dom_truth_only=True)))
 a.manifest.write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
if __name__=='__main__':main()
