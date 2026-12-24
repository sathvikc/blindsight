"""Frozen source-independent geometry/mark truth. Requires existing NumPy/OpenCV/Pillow, Poppler+PyMuPDF for PDF truth."""
import argparse, hashlib, json, subprocess
from pathlib import Path
import cv2
import numpy as np
import fitz

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def make(out,sources):
    out.mkdir(parents=True,exist_ok=True)
    cases=[]
    def save(name,split,group,img,truth,meta=None):
        p=out/(name+'.png'); assert cv2.imwrite(str(p),img)
        cases.append(dict(name=name,split=split,group=group,width=img.shape[1],height=img.shape[0],sha256=sha(p),truth=truth,meta=meta or {}))
    def truth(x,y,w,h,kind,state):return dict(box=[round(float(v),3) for v in (x,y,w,h)],kind=kind,state=state)
    def draw_mark(im,x,y,s,mark,color,t):
        if mark=="tick":
            pts=np.int32([[x+round(.20*s),y+round(.49*s)],[x+round(.42*s),y+round(.72*s)],[x+round(.76*s),y+round(.23*s)]])
            cv2.polylines(im,[pts],False,color,t,cv2.LINE_AA)
        elif mark=="cross":
            cv2.line(im,(x+round(.23*s),y+round(.23*s)),(x+round(.77*s),y+round(.77*s)),color,t,cv2.LINE_AA)
            cv2.line(im,(x+round(.77*s),y+round(.23*s)),(x+round(.23*s),y+round(.77*s)),color,t,cv2.LINE_AA)
        elif mark=="dot":
            cv2.circle(im,(x+s//2,y+s//2),max(2,round(s*.23)),color,-1,cv2.LINE_AA)
        elif mark=="faint":
            cv2.circle(im,(x+s//2,y+s//2),max(1,round(s*.1)),color,1,cv2.LINE_AA)
    def degrade(im,rng,i):
        if i%3==0:
            ok,b=cv2.imencode('.jpg',im,[cv2.IMWRITE_JPEG_QUALITY,int(rng.integers(76,96))]); assert ok
            im=cv2.imdecode(b,cv2.IMREAD_COLOR)
        elif i%5==0:
            im=cv2.GaussianBlur(im,(3,3),.5)
        return im
    for split,base,n in [('dev',13100,16),('confirm',27300,30)]:
        for i in range(n):
            rng=np.random.default_rng(base+i)
            H,W=510,710
            bg=int(rng.integers(218,255)); img=np.full((H,W,3),bg,np.uint8)
            color=tuple(int(v) for v in rng.integers(15,95,3))
            mark_color=(30,35,90) if i%4==0 else color
            labels=[]; kind='square' if i%2==0 else 'circle'
            s=int(rng.integers(17,33)); t=max(1,int(round(s*rng.uniform(.045,.105))))
            x=int(rng.integers(30,63)); y0=int(rng.integers(60,90)); step=int(rng.integers(s+17,s+36))
            nrows=int(rng.integers(4,7)); cv2.putText(img,"LOCAL WORKSHEET",(x,32),cv2.FONT_HERSHEY_SIMPLEX,.7,color,1,cv2.LINE_AA)
            for j in range(nrows):
                y=y0+j*step; dx=x+int(rng.integers(-1,2))
                state='empty' if (j+i)%3==0 else 'marked'
                if kind=='square':
                    cv2.rectangle(img,(dx,y),(dx+s-1,y+s-1),color,t,cv2.LINE_AA)
                    mark=('tick' if j%2 else 'cross')
                else:
                    cv2.circle(img,(dx+s//2,y+s//2),s//2,color,t,cv2.LINE_AA); mark='dot'
                if state=='marked':draw_mark(img,dx,y,s,mark,mark_color,max(1,round(s*.09)))
                cv2.putText(img,f"Option {j+1}   item {int(rng.integers(1,99))}",(dx+s+int(rng.integers(10,24)),y+int(.79*s)),cv2.FONT_HERSHEY_SIMPLEX,s/45,color,max(1,t-1),cv2.LINE_AA)
                labels.append(truth(dx,y,s,s,kind,state))
            save(f'{split}-positive-{i:02}',split,'synthetic',degrade(img,rng,i),labels)
        for i in range(14 if split=='dev' else 22):
            rng=np.random.default_rng(base+500+i)
            img=np.full((410,620,3),int(rng.integers(220,255)),np.uint8)
            c=(30,30,30); mode=i%7
            if mode==0: # no adjacent marks
                for j in range(5):cv2.rectangle(img,(45,40+j*65),(65,60+j*65),c,2)
            elif mode==1: # table, touching grid
                for x in range(35,280,25):cv2.line(img,(x,40),(x,290),c,1)
                for y in range(40,291,25):cv2.line(img,(35,y),(260,y),c,1)
                cv2.putText(img,'GRID DATA',(300,100),0,.8,c,1)
            elif mode==2: # unrelated isolated shapes
                for x,y in [(80,65),(170,130),(375,220),(95,300)]:cv2.circle(img,(x,y),11,c,2)
            elif mode==3: # interrupted sides
                for j in range(5):
                    y=35+j*61
                    cv2.line(img,(60,y),(80,y),c,2);cv2.line(img,(60,y),(60,y+20),c,2)
                    cv2.putText(img,'Item line',(100,y+17),0,.55,c,1)
            elif mode==4: # outlines larger than supported control
                for j in range(3):cv2.rectangle(img,(50,10+j*125),(145,105+j*125),c,2);cv2.putText(img,'Region plot',(180,70+j*125),0,.7,c,1)
            elif mode==5: # thin short rectangles
                for j in range(5):cv2.rectangle(img,(35,35+j*65),(89,45+j*65),c,1);cv2.putText(img,'Field line',(100,44+j*65),0,.55,c,1)
            else:
                for j in range(8):cv2.putText(img,'Ordinary words  100   Q  D  0',(35,32+j*44),0,.65,c,1,cv2.LINE_AA)
            save(f'{split}-negative-{i:02}',split,'negative',degrade(img,rng,i),[])
    # Official templates: PDF source truth independent of raster proposals.
    for name,page,group,crop in [('nps',22,'public_nps',(70,190,780,780)),('nrcs',1,'public_nrcs',(118,412,740,943))]:
        p=sources/(name+'.pdf')
        dst=out/(name+'-render')
        subprocess.run(['pdftoppm','-f',str(page),'-l',str(page),'-r','100','-png','-singlefile',str(p),str(dst)],check=True)
        im=cv2.imread(str(dst)+'.png'); assert im is not None
        Path(str(dst)+'.png').unlink()
        x0,y0,x1,y1=crop; img=im[y0:y1,x0:x1].copy()
        d=fitz.open(p); pg=d[page-1]; ts=[]
        if name=='nps':
            for b in pg.get_text('dict')['blocks']:
                for l in b.get('lines',[]):
                    for s in l['spans']:
                        if s['font']=='Wingdings-Regular' and s['text']=='\uf0a8':
                            ox,oy=s['origin'];ts.append(truth(ox*100/72+1-x0,oy*100/72-11.5-y0,11,11,'square','empty'))
            assert len(ts)==54
        else:
            for path in pg.get_drawings():
                r=path['rect']
                if abs(r.width-9)<.15 and abs(r.height-9)<.15 and len(path['items'])==4 and all(i[0]=='c' for i in path['items']):
                    ts.append(truth(r.x0*100/72-x0,r.y0*100/72-y0,r.width*100/72,r.height*100/72,'circle','empty'))
            assert len(ts)==16
        ts.sort(key=lambda t:(t['box'][0]>200,t['box'][1],t['box'][0]))
        save(name+'-blank','confirm',group,img,ts,{'page':page,'dpi':100,'crop':crop})
        if name=='nps':
            marked=img.copy(); mts=[]
            for j,t in enumerate(ts):
                z=dict(t);x,y,w,h=t['box']
                if j%4==1:
                    draw_mark(marked,round(x),round(y),round(w),'tick',(20,25,25),1)
                    z['state']='marked'
                mts.append(z)
            save('nps-controlled-marks','confirm','public_nps_marked',marked,mts,{'source':'nps-blank','synthetic_intervention':True})
    im=cv2.imread(str(sources/'wiki2.png'))
    ts=[truth(*x,'square',st) for x,st in [((58,72,36,36),'empty'),((58,139,36,33),'marked'),((58,200,37,32),'empty'),((60,292,35,32),'marked'),((59,348,37,29),'marked')]]
    save('wiki2','confirm','public_ui',im,ts,{'labels':'manual source pixels'})
    im=cv2.imread(str(sources/'wiki3.png'))
    ts=[truth(200,y,44,44,'circle',st) for y,st in [(233,'marked'),(304,'empty'),(375,'ambiguous'),(446,'ambiguous'),(515,'marked')]]
    save('wiki3','confirm','public_ui',im,ts,{'labels':'manual source pixels; disabled ambiguous'})
    for i,coords in [(0,[(5,8,12,12,'square','marked'),(5,24,12,12,'square','ambiguous'),(5,40,12,12,'square','empty'),(91,8,12,12,'square','ambiguous'),(91,24,12,12,'square','ambiguous'),(91,40,12,12,'square','ambiguous')]),(1,[(17,11,13,13,'square','marked'),(17,38,13,13,'square','ambiguous'),(17,64,13,13,'square','empty')]),(4,[(4,3,13,13,'circle','marked'),(4,23,13,13,'circle','empty'),(4,43,13,13,'circle','empty')]),(5,[(41,72,36,36,'square','empty'),(243,72,36,36,'square','marked'),(443,72,36,36,'square','empty')])]:
        save(f'wiki{i}-challenge','challenge','tiny_dark',cv2.imread(str(sources/f'wiki{i}.png')),[truth(*t) for t in coords])
    for name in ['bar_chart.png','landscape.jpg','photo_square.jpg','price_table.png','qr_code.png','street_scene.jpg','receipt.png']:
        im=cv2.imread(str(ROOT/'examples/images'/name)); assert im is not None
        if max(im.shape[:2])>1600:
            h,w=im.shape[:2]; a=1600/max(h,w); im=cv2.resize(im,(round(w*a),round(h*a)),interpolation=cv2.INTER_AREA)
        save('repo-'+Path(name).stem,'confirm','negative_real',im,[],{'source_sha256':sha(ROOT/'examples/images'/name)})
    return cases
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--sources',type=Path,required=True);a.add_argument('--out',type=Path,required=True);a.add_argument('--manifest',type=Path,required=True);v=a.parse_args()
    cases=make(v.out,v.sources)
    v.manifest.write_text(json.dumps(cases,indent=2)+'\n')
