from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import json,gzip,statistics
P=Path(__file__).resolve().parent
def read(n):
 p=P/n
 return json.loads(p.read_text()) if p.exists() else json.loads(gzip.decompress((P/(n+'.gz')).read_bytes()))
F=read('frozen-cases.json'); S=read('score.json');cases={x['id']:x for x in F['cases']}; rows={r['id']:r for r in S['cases']}; R=read('installed-results.json');font='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf';bold='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf';Fnt=lambda n,b=False:ImageFont.truetype(bold if b else font,n)
im=Image.new('RGB',(1400,1190),'#f8fafc');d=ImageDraw.Draw(im);d.text((40,24),'Separate frozen qualification study',font=Fnt(34,True),fill='#15253c');d.text((40,74),'Primary full-grid gate failed. A separate fresh cohort qualified; both negatives remain.',font=Fnt(19),fill='#593913')
for i,(id,name) in enumerate([('w3c-column-header','W3C WAI · column header'),('mediawiki-markup','MediaWiki Help · markup table')]):
 c=cases[id];r=rows[id];native=Image.open(P/'rasters'/(id+'.png'));a=R[next(j for j,x in enumerate(R) if x['id']==id and x['mode']=='old')]['tables']['tables'][r['candidate_index']];box=c['box'];pred=[round(n*s) for n,s in zip(a['bbox'],[*native.size,*native.size])];bounds=(max(0,min(box[0],pred[0])-15),max(0,min(box[1],pred[1])-15),min(native.width,max(box[2],pred[2])+15),min(native.height,max(box[3],pred[3])+15));roi=native.crop(bounds).convert('RGB');roi.thumbnail((615,300));sc=roi.width/(bounds[2]-bounds[0]);sy=roi.height/(bounds[3]-bounds[1]);td=ImageDraw.Draw(roi)
 for rect,col in ((box,'#047D75'),(pred,'#EA8B19')):td.rectangle(tuple(round((v-(bounds[j%2]))*(sc if j%2==0 else sy)) for j,v in enumerate(rect)),outline=col,width=3)
 x=45+i*680;d.text((x,124),name,font=Fnt(23,True),fill='#15253c');im.paste(roi,(x,170));d.text((x,478),f"{r['expected'][0]}×{r['expected'][1]} cells; IoU {r['iou']:.3f}; both versions identical",font=Fnt(20),fill='#15253c');d.text((x,512),f"Peak {r['post_hwm_mib'][0]:.1f} → {r['post_hwm_mib'][1]:.1f} MiB",font=Fnt(24,True),fill='#006b62')
d.rectangle((47,552,65,570),outline='#047D75',width=3);d.text((74,549),'Authored DOM grid',font=Fnt(18),fill='#354154');d.rectangle((290,552,308,570),outline='#EA8B19',width=3);d.text((318,549),'Observed detector box (unchanged)',font=Fnt(18),fill='#354154');
d.text((40,598),'All 10 supplementary cases · parent-process peak MiB',font=Fnt(27,True),fill='#15253c');d.rectangle((881,605,899,620),fill='#a2aab7');d.text((906,600),'Old',font=Fnt(18),fill='#354154');d.rectangle((973,605,991,620),fill='#197b75');d.text((998,600),'New',font=Fnt(18),fill='#354154');d.text((1180,600),'Peak saved',font=Fnt(18),fill='#354154');
for i,r in enumerate(S['cases']):
 y=650+i*47;d.text((45,y),r['id'],font=Fnt(18),fill='#354154'); x=470
 for j,(v,col) in enumerate(zip(r['post_hwm_mib'],('#a2aab7','#197b75'))):d.rounded_rectangle((x,y+j*17,x+round(v*3.9),y+14+j*17),radius=2,fill=col)
 d.text((1180,y),f"{r['benefit_mib']:+.1f} MiB",font=Fnt(18,True),fill='#197b75' if r['qualifies'] else '#626e80')
d.text((44,1136),'Sources: W3C WAI Tables tutorial, MediaWiki Help:Tables. Full proof and attribution in README.',font=Fnt(17),fill='#354154');im.save(P/'proof.png')
