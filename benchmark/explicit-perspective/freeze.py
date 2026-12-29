"""Freeze inputs and independent geometry before any OCR output."""
from pathlib import Path
import cv2,numpy as np,json,hashlib,xml.etree.ElementTree as ET
from PIL import Image
P=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def quad(box):l,t,r,b=box;return [[l,t],[r,t],[r,b],[l,b]]
def mapping(points,H):
 a=np.array(points,dtype=np.float64).reshape(1,-1,2)
 return cv2.perspectiveTransform(a,H).reshape(-1,2).tolist()
def bounds(w):
 return [float(w.attrib[k])*2 for k in ('xMin','yMin','xMax','yMax')]
def union(bs):return [min(b[0] for b in bs),min(b[1] for b in bs),max(b[2] for b in bs),max(b[3] for b in bs)]
def write(im,path):cv2.imwrite(str(path),im);return sha(path)
plan={'fda':[(0,'Handling Flour Safely:'),(14,'OUTBREAK'),(19,'Dos and Don’ts'),(29,'cookie and pastry dough'),(47,'March 2022')],
'nasa':[(0,'National Aeronautics'),(14,'The Telescope'),(15,'Cassegrain reflector,'),(10,'95 minutes.'),(54,'NASAfacts')],
'va':[(0,'Food Safety:'),(1,'Clean, Separate, Cook'),(9,'Hand washing instructions:'),(24,'disposable towel.'),(35,'Page 1')]}
shapes={'near-front':[[360,60],[1220,62],[1222,1155],[358,1157]],'side-oblique':[[510,150],[1120,78],[1410,1000],[170,1140]],'low-oblique':[[500,220],[1060,232],[1505,1000],[90,1100]]}
rows=[]
for id,queries in plan.items():
 lines=ET.parse(P/f'{id}.xml').findall('.//{*}line');img=cv2.imread(str(P/f'{id}-front.png'));h,w=img.shape[:2];expected=[]
 for i,q in queries:
  words=lines[i].findall('{*}word');tok=q.split();words_txt=[x.text for x in words]
  start=next(j for j in range(len(words)-len(tok)+1) if words_txt[j:j+len(tok)]==tok)
  expected.append({'query':q,'front_word_boxes':[bounds(x) for x in words[start:start+len(tok)]]})
 corners=np.float32([[0,0],[w-1,0],[w-1,h-1],[0,h-1]])
 for condition,corners2 in shapes.items():
  q=np.float32(corners2);H=cv2.getPerspectiveTransform(corners,q)
  im=cv2.warpPerspective(img,H,(1600,1200),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT,borderValue=(77,86,96))
  f=P/f'{id}-{condition}.png'
  # Pixel-center homography: word coordinates from PDF are edge coordinates, so translate by half a pixel.
  oracle=[]
  for x in expected:
   mapped=[]
   for b in x['front_word_boxes']:
    z=np.asarray(quad(b))-.5;dst=np.asarray(mapping(z,H))+.5;mapped.append(dst.tolist())
   oracle.append({**x,'source_word_quads':mapped})
  rows.append({'id':f'{id}-{condition}','family':id,'kind':'known_projective_real_document','image_size':[1600,1200],'output_size':[w,h],'quad':q.tolist(),'input_sha256':write(im,f),'source_front_sha256':sha(P/f'{id}-front.png'),'queries':oracle})
# Actual photographs: approximate positions independently annotated on unwarped preview. Only literal short headings, not OCR results.
for id,preview_size,q,sz,targets in [
 ('letter',(1046,1200),[[148,119],[943,119],[950,1120],[149,1121]],[1100,1424], [('Letter (paper size)',[[219,207,287,233],[301,207,374,233],[381,207,464,233]]),('See also',[[218,468,254,488],[257,467,295,488]])]),
 ('marker',(900,1200),[[83,168],[808,168],[865,1088],[73,1119]],[850,1050],[('FORT BELKNAP',[[215,184,397,228],[427,181,700,227]]),('SETTLERS AND TRAVELERS.',[[163,440,319,466],[322,440,382,466],[394,440,562,463]])])]:
 path=P/'sources'/f'{id}.jpg';im=np.asarray(Image.open(path).convert('RGB'));h,w=im.shape[:2]
 factor=np.array([w/preview_size[0],h/preview_size[1]])
 # preview and source coordinate scaling maps edges independently; corners center are approximate click annotations
 q=(np.asarray(q)*factor).tolist()
 # Freeze resized to at most 1800 due original library safety/path budget; no geometric correction.
 scale=min(1,1800/max(w,h));rw,rh=round(w*scale),round(h*scale);f=P/f'{id}-actual.png';res=np.asarray(Image.fromarray(im).resize((rw,rh),Image.Resampling.LANCZOS))[:,:,::-1].copy();adjust=np.array([rw/w,rh/h])
 q=(np.asarray(q)*adjust).tolist()
 oracle=[{'query':name,'source_word_quads':[(np.asarray(quad(b))*factor*adjust).tolist() for b in bs]} for name,bs in targets]
 rows.append({'id':f'{id}-actual','family':id,'kind':'actual_photo_manual_approximate','image_size':[rw,rh],'output_size':sz,'quad':q,'input_sha256':write(res,f),'source_sha256':sha(path),'queries':oracle})
# SmartDoc one correlated actual datasheet: independent XML corners, short headings manually selected from raw frame 130.
ref=json.loads((P/'smartdoc-frames.json').read_text());reference=next(x for x in ref if x['frame']==130)
# No separately authored precise text geometry for this video: label text only, not scored as true mapped boxes.
targets=['Features','Mechanical Data','Maximum Ratings']
for r in ref:
 rows.append({**r,'family':'smartdoc-datasheet001','kind':'actual_video_xml_corners_text_only','output_size':[1120,1584],'input_sha256':r['sha256'],'queries':[{'query':t} for t in targets]})
for id in ('latex','postal'):
 path=P/'sources'/f'{id}.jpg';im=np.asarray(Image.open(path).convert('RGB'));h,w=im.shape[:2]
 scale=min(1,1800/max(w,h));rw,rh=round(w*scale),round(h*scale);f=P/f'{id}-partial.png';res=np.asarray(Image.fromarray(im).resize((rw,rh),Image.Resampling.LANCZOS))[:,:,::-1].copy()
 rows.append({'id':f'{id}-partial','family':id,'kind':'actual_cropped_no_complete_plane','image_size':[rw,rh],'input_sha256':write(res,f),'source_sha256':sha(path),'queries':[],'quad':None,'output_size':None})
(P/'frozen.json').write_text(json.dumps(rows,indent=2,ensure_ascii=False)+'\n')
print(len(rows),sum(len(r['queries']) for r in rows),sha(P/'frozen.json'))
