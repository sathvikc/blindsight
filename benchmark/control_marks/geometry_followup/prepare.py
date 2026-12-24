"""Source-defined truth for the peer-reported geometry false positives."""
import argparse, hashlib, json, subprocess
from pathlib import Path
import cv2
import numpy as np
import fitz

def main(out,sources,manifest):
    out.mkdir(parents=True,exist_ok=True)
    rows=[]
    def save(name,split,group,im,truth):
        p=out/(name+'.png');assert cv2.imwrite(str(p),im)
        rows.append(dict(name=name,split=split,group=group,width=im.shape[1],height=im.shape[0],sha256=hashlib.sha256(p.read_bytes()).hexdigest(),truth=truth))
    for kind in ('O','Q','D','0','grid'):
        im=np.full((480,620,3),245,np.uint8)
        for i in range(5):
            x=65;y=50+65*i;s=24;c=(20,20,20)
            if kind=='grid':
                for k in range(3):cv2.rectangle(im,(x+k*s,y),(x+(k+1)*s,y+s),c,1)
            else:cv2.putText(im,kind,(x,y+s),0,.8,c,2,cv2.LINE_AA)
            cv2.putText(im,'Row item '+str(i),(x+s+22,y+s-3),0,.55,c,1,cv2.LINE_AA)
        save('peer-'+kind,'dev','peer-negative',im,[])
    for split,count,seed in [('dev',20,61250),('confirm',48,98211)]:
        for i in range(count):
            rng=np.random.default_rng(seed+i)
            im=np.full((540,730,3),int(rng.integers(222,255)),np.uint8)
            c=tuple(map(int,rng.integers(10,65,3)));s=int(rng.integers(15,35));t=int(rng.integers(1,3))
            x=int(rng.integers(45,85));spacing=int(rng.integers(48,68));y0=33
            mode=i%6
            font=int(rng.integers(0,8)); font=(font | cv2.FONT_ITALIC) if i%4==0 else font
            for j in range(6):
                y=y0+j*spacing
                if mode in (0,1):
                    chars=['O','Q','D','0','B','C','G','8','A','P','R','U']
                    char=chars[(i//6+j*(i%3))%len(chars)]
                    cv2.putText(im,char,(x,y+s),font,s/28,c,t,cv2.LINE_AA)
                elif mode==2:
                    for k in range(2+i%4):cv2.rectangle(im,(x+k*s,y),(x+(k+1)*s,y+s),c,t,cv2.LINE_AA)
                elif mode==3:
                    cv2.rectangle(im,(x,y),(x+s,y+s),c,t)
                    cv2.line(im,(x,y+s//2),(x+s,y+s//2),c,t)
                    cv2.rectangle(im,(x+s,y-s//2),(x+2*s,y+s+s//2),c,t)
                elif mode==4:
                    ctr=(x+s//2,y+s//2);pts=cv2.boxPoints((ctr,(s,s),float(17+i%30))).astype(np.int32)
                    cv2.polylines(im,[pts],True,c,t,cv2.LINE_AA)
                else:
                    cv2.ellipse(im,(x+s//2,y+s//2),(max(2,s//3),s//2),float(i%3*10),0,360,c,t,cv2.LINE_AA)
                cv2.putText(im,'Row item '+str(j),(x+max(4*s,70)+18 if mode in (2,3) else x+s+23,y+s-3),0,.55,c,1,cv2.LINE_AA)
            if i%4==0:
                _,jpg=cv2.imencode('.jpg',im,[cv2.IMWRITE_JPEG_QUALITY,85]);im=cv2.imdecode(jpg,cv2.IMREAD_COLOR)
            save(f'{split}-neg-{i:02d}',split,['glyph','glyph','grid','grid','rotated','ellipse'][mode],im,[])
        for i in range(count//2):
            rng=np.random.default_rng(seed+1000+i)
            im=np.full((500,670,3),int(rng.integers(218,255)),np.uint8)
            c=tuple(map(int,rng.integers(10,80,3)));s=int(rng.integers(16,36));t=int(rng.integers(1,3))
            x=int(rng.integers(40,80));space=s+int(rng.integers(17,36));kind='square' if i%2==0 else 'circle'
            truth=[]
            for j in range(6):
                y=35+j*space
                mark=(j+i)%3==1
                if kind=='square':
                    cv2.rectangle(im,(x,y),(x+s-1,y+s-1),c,t,cv2.LINE_AA)
                    if mark:
                        if j%2:cv2.polylines(im,[np.int32([[x+int(.22*s),y+int(.45*s)],[x+int(.40*s),y+int(.69*s)],[x+int(.79*s),y+int(.22*s)]])],False,c,max(1,t),cv2.LINE_AA)
                        else:
                            cv2.line(im,(x+int(.23*s),y+int(.23*s)),(x+int(.77*s),y+int(.77*s)),c,max(1,t),cv2.LINE_AA)
                            cv2.line(im,(x+int(.23*s),y+int(.77*s)),(x+int(.77*s),y+int(.23*s)),c,max(1,t),cv2.LINE_AA)
                else:
                    cv2.circle(im,(x+s//2,y+s//2),s//2,c,t,cv2.LINE_AA)
                    if mark:cv2.circle(im,(x+s//2,y+s//2),max(2,round(.22*s)),c,-1,cv2.LINE_AA)
                cv2.putText(im,'Option '+str(j+1)+' item',(x+s+int(rng.integers(13,30)),y+int(.76*s)),int(rng.integers(0,5)),.44,c,1,cv2.LINE_AA)
                truth.append(dict(box=[x,y,s,s],kind=kind,state='marked' if mark else 'empty'))
            if i%4==0:
                _,jpg=cv2.imencode('.jpg',im,[cv2.IMWRITE_JPEG_QUALITY,87]);im=cv2.imdecode(jpg,cv2.IMREAD_COLOR)
            elif i%5==0:im=cv2.GaussianBlur(im,(3,3),.45)
            save(f'{split}-pos-{i:02d}',split,'synthetic-positive',im,truth)
    # Previously unused pages of the same licensed public-domain source PDFs.
    # Retain only blank checklist section, not signatures, certification or records.
    for name,page,crop in [('nps',4,(85,168,795,865)),('nrcs',2,(105,105,795,410))]:
        p=sources/(name+'.pdf'); d=fitz.open(p);pg=d[page-1]
        dst=out/(name+'-unused');subprocess.run(['pdftoppm','-f',str(page),'-l',str(page),'-r','100','-png','-singlefile',str(p),str(dst)],check=True)
        im=cv2.imread(str(dst)+'.png');Path(str(dst)+'.png').unlink()
        x0,y0,x1,y1=crop;im=im[y0:y1,x0:x1].copy();truth=[]
        if name=='nps':
            for b in pg.get_text('dict')['blocks']:
                for l in b.get('lines',[]):
                    for s in l['spans']:
                        if s['font']=='Wingdings-Regular' and s['text']=='\uf0a8':
                            ox,oy=s['origin'];truth.append(dict(box=[ox*100/72+1-x0,oy*100/72-11.5-y0,11,11],kind='square',state='empty'))
            assert len(truth)==16
        else:
            for path in pg.get_drawings():
                r=path['rect']
                if abs(r.width-9)<.15 and abs(r.height-9)<.15 and len(path['items'])==4 and all(i[0]=='c' for i in path['items']):
                    truth.append(dict(box=[r.x0*100/72-x0,r.y0*100/72-y0,r.width*100/72,r.height*100/72],kind='circle',state='empty'))
            assert len(truth)==8
        save(name+'-unused','confirm','public-'+name,im,truth)
    manifest.write_text(json.dumps(rows,indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--sources',type=Path,required=True);p.add_argument('--manifest',type=Path,required=True);a=p.parse_args();main(a.out,a.sources,a.manifest)
