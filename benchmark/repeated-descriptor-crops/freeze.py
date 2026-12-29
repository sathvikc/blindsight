from pathlib import Path
import hashlib,json,math,shutil
import fitz
from PIL import Image
sha=lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
pdf=Path('../fda3500.pdf'); assert sha(pdf)=='1147d7c86bb002cba7fb9352ca8e3402524d8fa0236916b7bf7e5dcdcf88bf9c'
shutil.copyfile('../document-handoff/master.png','document.png'); assert sha('document.png')=='0c066d8676b71ecfad36de347fca15c0fb8e7362cb634c6acebfe1b3c4c3bec7'
with fitz.open(pdf) as d:
 page=d[2]; labels=['Low Test Range','High Test Range','Date (e.g., 01-Jan-1900)','Additional comments','C. PRODUCT AVAILABILITY','Page 3 of 8']; targets=[]
 for label in labels:
  match=page.search_for(label);assert len(match)==1,(label,match)
  rect=list(match[0]); box=[math.floor(rect[0]*2)-6,math.floor(rect[1]*2)-6,math.ceil(rect[2]*2)+6,math.ceil(rect[3]*2)+6]
  targets.append(dict(text=label,box=box,pdf_bbox=rect))
 targets.append(dict(text='',box=[100,480,400,680],control='blank interior'))
ui=json.load(open('ui-truth.json')); assert sha('ui.png')==ui['raster_sha256']; ui['targets'].append(dict(text='',box=[700,270,960,320],control='blank white header interior'))
for file,rows in [('document.png',targets),('ui.png',ui['targets'])]:
 with Image.open(file) as im:
  for row in rows:
   if row['text']=='': assert len(im.crop(tuple(row['box'])).getcolors(maxcolors=2))==1
freeze={'protocol':'No OCR outputs consulted. Six literal independent PDF labels plus one blank; complete first seven-button authored UI row plus one blank. Crop edges fixed. OCR compare literal normalized whitespace, case-sensitive; full filter uses center inside fixed rectangle and spatial order by returned word sequence. Manual crop uses original native RGB ordinary opaque source decoded once. Compare OCR+stats+colors and stats+colors alone, full extraction+filter only for OCR, no claim that local/global stats are same. 5 rounds rotated A1/A2/B plus full; no tuning.', 'sources':[{'id':'document','path':'document.png','sha256':sha('document.png'),'size':[1224,1584],'pdf_sha256':sha(pdf),'targets':targets},{'id':'ui','path':'ui.png','sha256':sha('ui.png'),'size':ui['size'],'targets':ui['targets'],'source':ui['source'],'source_hashes':ui['source_hashes'],'browser':ui['browser']}]}
Path('freeze.json').write_text(json.dumps(freeze,indent=2)+'\n'); print(sha('freeze.json')); print(json.dumps([x['targets'] for x in freeze['sources']],indent=2))
