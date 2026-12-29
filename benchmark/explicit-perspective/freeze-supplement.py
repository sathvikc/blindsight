"""Separate exploratory signage cohort frozen after original results, before these images' OCR."""
from pathlib import Path
import numpy as np,cv2,json,hashlib
from PIL import Image
P=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def quad(b):l,t,r,d=b;return [[l,t],[r,t],[r,d],[l,d]]
rows=[]
# Whole original camera resolution; manually approximate pixel labels at recorded preview sizes.
# Wheeler explicitly selects only lower rectangular sign; another sign is in a separate plane.
for k,preview,corners,sz,queries in [
 ('wheeler',(1277,1200),[[406,598],[834,596],[844,1028],[420,1026]],[1250,1250],[('Vermont Land',[[451,734,671,773],[679,736,795,773]]),('Trust',[[454,779,593,818]]),('protected in partnership',[[525,689,609,710],[613,689,630,710],[635,689,750,711]])]),
 ('whale',(1594,1200),[[968,500],[1329,454],[1320,984],[965,860]],[1050,1500],[('Whale Rock',[[972,502,1019,519],[1022,499,1059,517]]),('Trail Description',[[1076,786,1098,795],[1099,789,1124,800]]),('Protect Yourself',[[1184,809,1207,819],[1208,812,1244,824]])])]:
 path=P/'sources'/f'{k}.jpg';im=np.asarray(Image.open(path).convert('RGB'));h,w=im.shape[:2];factor=np.array([w/preview[0],h/preview[1]])
 # Confirm exact thumbnail dimensions, then map annotations to original.
 assert Image.open(P/f'{k}-preview.png').size==preview
 q=(np.asarray(corners)*factor).tolist()
 dest=P/f'{k}-actual.png';cv2.imwrite(str(dest),im[:,:,::-1].copy())
 oracle=[{'query':q,'source_word_quads':[(np.asarray(quad(b))*factor).tolist() for b in boxes]} for q,boxes in queries]
 rows.append({'id':f'{k}-actual','family':k,'kind':'actual_sign_manual_approximate','image_size':[w,h],'quad':q,'output_size':sz,'input_sha256':sha(dest),'source_sha256':sha(path),'queries':oracle})
out=P/'supplement.json';out.write_text(json.dumps(rows,indent=2)+'\n');print(sha(out),len(rows),sum(len(r['queries']) for r in rows))
