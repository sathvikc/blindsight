from pathlib import Path
import fitz,hashlib,json,math
p=fitz.open('sources/cms-language.pdf')[7];z=2;pix=p.get_pixmap(matrix=fitz.Matrix(z,z),alpha=False);pix.save('cms-hindi-page.png'); sha=lambda b:hashlib.sha256(b).hexdigest();cases=[]
for id,roi,queries in [('cms-mixed-line',[370,924,1278,964],['यदि आपको,','या आप जिस','[insert Exchange, QHP']),('cms-mixed-multiline',[364,918,1306,1060],['यदि आपको,','या आप जिस','[insert number here]'])]:
 ts=[]
 for q in queries:
  boxes=[[v*z for v in b] for b in p.search_for(q)]; boxes=[b for b in boxes if roi[0]<=b[0] and roi[1]<=b[1] and b[2]<=roi[2] and b[3]<=roi[3]]
  print(id,q,boxes);ts.append({'text':q,'bbox':boxes[0] if len(boxes)==1 else None,'authored_count':1})
 cases.append({'id':id,'family':'cms_prior','path':'cms-hindi-page.png','sha256':sha(Path('cms-hindi-page.png').read_bytes()),'size':[pix.width,pix.height],'targets':ts,'roi':roi,'kind':'language_supplement','eligible':'none','languages':[None,'hin','hin+eng','eng+hin','missing+eng','eng+missing']})
Path('mixed-freeze.json').write_text(json.dumps({'source':{'sha256':sha(Path('sources/cms-language.pdf').read_bytes()),'url':'https://www.cms.gov/files/document/appendix-b-sample-translated-taglinespdf','previously studied':True},'packs':{x.name:sha(x.read_bytes()) for x in Path('tessdata').glob('*')},'cases':cases},indent=2,ensure_ascii=False)+'\n')
