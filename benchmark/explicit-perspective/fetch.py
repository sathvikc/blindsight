"""Fetch only pinned public sources; store locally, never bundle raw imagery."""
from pathlib import Path
from urllib.request import Request,urlopen
import hashlib,json,subprocess,tarfile,cv2,xml.etree.ElementTree as ET
from PIL import Image
P=Path(__file__).resolve().parent
sources=json.loads((P/'sources.json').read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
(P/'sources').mkdir(exist_ok=True)
for s in sources:
 f=P/'sources'/s['file']
 if not f.exists():
  with urlopen(Request(s['url'],headers={'User-Agent':'BlindSight public image benchmarking (https://github.com/sathvikc/blindsight)'}),timeout=90) as r:
   data=r.read(30_000_001)
  if len(data)>30_000_000:raise ValueError('fixture size limit')
  f.write_bytes(data)
 assert sha(f)==s['sha256'],s['file']
 if f.suffix=='.jpg':
  im=Image.open(f);im.thumbnail((1600,1200));im.save(P/(f.stem+'-preview.png'))
 if f.suffix=='.pdf':
  subprocess.run(['pdftoppm','-f','1','-l','1','-r','144','-png','-singlefile',str(f),str(P/(f.stem+'-front'))],check=True)
  subprocess.run(['pdftotext','-f','1','-l','1','-bbox-layout',str(f),str(P/(f.stem+'.xml'))],check=True)
with tarfile.open(P/'sources/smartdoc.tar.gz') as tar:
 with tar.extractfile('sampleDataset/input_sample/background00/datasheet001.avi') as f:(P/'datasheet.avi').write_bytes(f.read())
 with tar.extractfile('sampleDataset/input_sample_groundtruth/background00_gt/datasheet001.gt.xml') as f:et=ET.parse(f)
cap=cv2.VideoCapture(str(P/'datasheet.avi'));rows=[]
for i in (10,70,130,190):
 cap.set(cv2.CAP_PROP_POS_FRAMES,i-1);ok,a=cap.read();assert ok
 b=et.find(f'.//frame[@index="{i}"]');assert b.attrib['rejected']=='false'
 pts={t.attrib['name']:[float(t.attrib['x']),float(t.attrib['y'])] for t in b.findall('point')}
 f=P/f'smartdoc-{i}.png';cv2.imwrite(str(f),a)
 rows.append({'id':f'smartdoc-{i}','frame':i,'quad':[pts[k] for k in ('tl','tr','br','bl')],'sha256':sha(f),'image_size':[a.shape[1],a.shape[0]]})
cap.release();(P/'smartdoc-frames.json').write_text(json.dumps(rows,indent=2))
