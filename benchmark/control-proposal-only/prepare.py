"""Freeze independently annotated visible boxes; source rasters are not redistributed."""
import argparse, hashlib, json
from pathlib import Path
import fitz
from PIL import Image

SOURCES={
'irs-w8bene.pdf':('https://www.irs.gov/pub/irs-pdf/fw8bene.pdf','IRS W-8BEN-E, blank status sections pp1–2','IRS'),
'irs-w9.pdf':('https://www.irs.gov/pub/irs-pdf/fw9.pdf','IRS W-9 blank classification section','IRS'),
'epa.pdf':('https://www.epa.gov/sites/default/files/2018-05/documents/app-1-checklists-lqg.pdf','EPA inspection checklist p2 and text negative','EPA'),
'nchs-scan.pdf':('https://www.cdc.gov/nchs/data/series/sr_02/sr02_090.pdf','CDC/NCHS 1982 report, blank scanned technical checklist p8','CDC'),
'nhsn.pdf':('https://www.cdc.gov/nhsn/forms/57.151_REHABFacSurv_BLANK.pdf','CDC/NHSN blank rehabilitation facility survey pp11,17','CDC'),
'fhwa.pdf':('https://highways.fhwa.dot.gov/media/114481','FHWA example Texas Federal Lands Access Program, blank work checklist p3','FHWA'),
'cms-qip.pdf':('https://www.cms.gov/medicare/health-plans/medicare-advantage-quality-improvement-program/downloads/cy16qipau2template2.pdf','CMS 2016 blank QIP template','CMS'),
'nih-tech.pdf':('https://www.techtransfer.nih.gov/sites/default/files/documents/pdfs/AbstractTemplate.pdf','NIH marketing abstract template, development stage only','NIH')}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def row(x,ys,w=12,h=None):
 return [dict(box=[x,y,x+w,y+(h or w)],kind='square',state='empty') for y in ys]
def main():
 ap=argparse.ArgumentParser();ap.add_argument('source',type=Path);ap.add_argument('output',type=Path);ap.add_argument('manifest',type=Path);a=ap.parse_args();a.output.mkdir(parents=True,exist_ok=True)
 m={'sources':{n:dict(url=u,description=d,family=f,sha256=sha(a.source/n),rights='Public US federal publication; no source rasters redistributed') for n,(u,d,f) in SOURCES.items()},'cases':[]}
 def add(id,source,im,truth,recipe,negative=False,category='public'):
  p=a.output/(id+'.png');im.save(p);m['cases'].append(dict(id=id,source=source,category=category,size=list(im.size),sha256=sha(p),truth=truth,negative=negative,recipe=recipe))
 def pdf(id,source,page,crop,truth=None,negative=False,widget_count=None):
  d=fitz.open(a.source/source);p=d[page-1]
  if widget_count is not None:
   truth=[]
   for w in p.widgets():
    if w.field_type not in (2,5):continue
    b=[float(v)*1.5 for v in w.rect]
    if not (b[0]>=crop[0] and b[1]>=crop[1] and b[2]<=crop[2] and b[3]<=crop[3]):continue
    assert w.field_value in ('','Off')
    truth.append(dict(box=b,kind='square',state='empty',widget_xref=w.xref))
   assert len(truth)==widget_count
  r=p.get_pixmap(matrix=fitz.Matrix(3,3),alpha=False);im=Image.frombytes('RGB',(r.width,r.height),r.samples).crop(tuple(round(v*2) for v in crop))
  mapped=[{**t,'box':[round((v-crop[i%2])*2,3) for i,v in enumerate(t['box'])]} for t in truth]
  add(id,source,im,mapped,dict(page=page,crop_preview=crop,render_scale=3,widget_truth_only=widget_count is not None),negative)
 pdf('irs-w8-status','irs-w8bene.pdf',1,[54,393,865,905],widget_count=47)
 pdf('irs-w8-types','irs-w8bene.pdf',2,[54,125,865,1035],widget_count=22)
 pdf('irs-w9-class','irs-w9.pdf',1,[85,233,680,412],widget_count=8)
 epa=row(391,[117])+row(445,[117])+row(490,[331])+row(553,[331])+row(67,[365,383,401,418])+row(236,[365,383,401,418])+row(437,[365,383,401])+row(675,[365,383,401])+row(83,[487])+row(283,[487])+row(607,[487])+row(661,[723])+row(715,[723])+row(67,[777,798,820,841,863,885,906])+row(256,[939,960])+row(503,[939])
 pdf('epa-checklist','epa.pdf',2,[55,110,866,986],epa)
 pdf('epa-grid-negative','epa.pdf',2,[58,540,866,712],[],True)
 # Actual embedded historical page scan, rendered independently, no personal field crop.
 scan=row(269,[673,686,699,712,725,738,751,763,776,789,802,815],10)+row(472,[673,686,699,712,725,738,751,763,776,789,802,815],10)+row(656,[673,686,699,712,725,738,764,777,790],10)
 pdf('nchs-scan-therapy','nchs-scan.pdf',8,[242,632,824,835],scan)
 pdf('nchs-scan-text-negative','nchs-scan.pdf',8,[50,906,826,1100],[],True)
 nhsn=row(177,[236],9)+row(372,[236],9)+row(561,[236],9)+row(108,[317,484,726],9)+row(162,[335,354,391,410,428,447,503,521,559,614,652,689,745,800,837,875,931,968],9)
 pdf('nhsn-prevention','nhsn.pdf',17,[95,150,866,990],nhsn)
 pdf('fhwa-work','fhwa.pdf',3,[12,700,883,1082],widget_count=28)
 pdf('cms-qip-barriers','cms-qip.pdf',1,[105,470,720,704],row(175,[529,552,576,600,623,645,669],12)+row(391,[529,552,576,600,623],12))
 pdf('nih-development','nih-tech.pdf',1,[469,889,808,1105],widget_count=6)
 for b in json.loads((a.output/'browser-truth.json').read_text()):
  p=a.output/(b['id']+'.png');im=Image.open(p);m['cases'].append(dict(id=b['id'],source='browser-controlled',category='controlled-browser',size=list(im.size),sha256=sha(p),truth=b['truth'],negative=b['negative'],recipe=dict(group=b['group'],dom_truth_only=True)))
 a.manifest.write_text(json.dumps(m,indent=2)+'\n')
if __name__=='__main__':main()
