"""Freeze manually adjudicated source intervals and deterministic controls, no detector import."""
import hashlib, json, math
from pathlib import Path
import numpy as np
from PIL import Image
HERE=Path(__file__).parent
# Coordinates in the native RGB derivative; ground truth is manual visual interval
# annotation at selected visible boundary, refined using independent raw pixel inspection.
# No extractor, LSD, Hough or fitted candidate was run on these images.
# A narrow stroke is judged by its outer edge. Truth uncertainty <= approximately 2px.
ANNOTATIONS={
 'channel': [
 ('frame-top',(45,6.5),(465,6.5)),('frame-right',(477.5,25),(477.5,180)),
 ('blank-top',(45,37),(170,37),False),('curved-stream',(232,131),(330,131),False)],
 'mesa': [
 ('profile-left-upper',(78.5,170),(78.5,320)),('profile-left-lower',(78.5,380),(78.5,465)),
 ('color-column-left',(106.5,56),(106.5,130)),
 ('blank-right',(470,270),(470,425),False),('uneven-right-profile',(326,379),(407,550),False)],
 'barracks': [
 ('front-gable',(132.5,256.5),(325,60)),('front-upper-roof',(433,52),(640,83)),
 ('porch-roof',(10,430),(480,303)),('right-roof',(685,126),(829,363)),
 ('sky',(535,16),(845,16),False),('siding-crossgrain',(400,207),(400,280),False)],
 'declaration': [
 ('left-roof',(70,121.5),(58,196)),('upper-roof',(83,82.5),(175,87.5)),
 ('sky',(20,30),(20,170),False),('roof-texture',(115,103),(150,139),False)],
 'bridge-photo': [
 ('far-top-beam',(210,188),(460,226)),('front-top-beam',(224,261),(350,245)),
 ('landscape',(267,20),(448,20),False),('uneven-ground',(310,302),(460,302),False)],
 'school-plan': [
 ('top-floor-outline',(155,617),(450,617)),('left-building-outline',(142,130),(142,200)),
 ('blank-paper',(40,550),(220,550),False),('hatch-and-wall',(461,124),(461,205),False)],
}
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def freeze(root):
 sources=json.loads((root/'sources.json').read_text())
 cases=[]
 for s in sources:
    k=s['id']; p=root/'raster'/f'{k}.png'
    s['sha256_source']=sha(root/'source'/f'{k}.img');s['sha256_rgb_png']=sha(p)
    s['size']=list(Image.open(p).size)
    if k=='barracks':s['credit']='NPS asset, restored south face'
    if k=='declaration':s['credit']='NPS asset, Declaration House'
    if k=='bridge-photo':s['credit']='NPS image, courtesy Zion National Park'
    for j,(label,a,b,*is_positive) in enumerate(ANNOTATIONS[k]):
      positive=not is_positive
      d=np.asarray(b,float)-a; n=np.array([-d[1],d[0]])/np.linalg.norm(d)
      # Approximate input anchors are displaced from hand-read truth; fixed signed jitter.
      jitter=(2,-3) if j%2 else (-3,2)
      q=np.array([a+n*jitter[0],b+n*jitter[1]])
      cases.append({'id':f'{k}/{label}','source':k,'kind':'real','family':s['family'],
        'query':q.round(3).tolist(),'truth':[a,b] if positive else None})
 controls=[]
 # independent analytic image geometry; antialias by area pixel sampling.
 for i in range(24):
   h,w=120,200; yy,xx=np.mgrid[:h,:w]; rng=np.random.default_rng(67403+i)
   slope=[0,.12,-.18,.37][i%4]; x0,x1=30,170; y0=60+slope*(x0-100);y1=60+slope*(x1-100)
   yline=60+slope*(xx-100)
   signed=(yy-yline)/math.sqrt(1+slope*slope)
   mode=['solid','solid','solid','solid','gap','parallel','curve','blank'][i//3]
   if mode=='solid': img=50+145*np.clip(.5+signed,0,1)
   elif mode=='gap': img=np.where(abs(xx-100)<25,120,50+145*np.clip(.5+signed,0,1))
   elif mode=='parallel': img=40+180*(np.abs(signed)<3.5)
   elif mode=='curve': img=50+145*np.clip(.5+signed-.006*(xx-100)**2,0,1)
   else: img=np.full((h,w),120.)
   if i%3==1: img=255-img
   if i%3==2: img=img+rng.normal(0,4,(h,w))
   img=np.rint(img).clip(0,255).astype('uint8')
   cid=f'control-{i:02d}'; path=root/'raster'/f'{cid}.png'
   Image.fromarray(img).convert('RGB').save(path)
   d=np.array([x1-x0,y1-y0]); n=np.array([-d[1],d[0]])/np.linalg.norm(d)
   a=np.array([x0,y0]);b=np.array([x1,y1]);query=np.array([a-3*n,b+2*n])
   # Truth comparison uses longitudinal endpoints on the annotated boundary.
   cases.append({'id':cid,'source':cid,'kind':'synthetic','family':'synthetic','mode':mode,
     'query':query.round(3).tolist(),'truth':[a.tolist(),b.tolist()] if mode=='solid' else None,
     'sha256_rgb_png':sha(path)})
 (HERE/'truth.json').write_text(json.dumps({'sources':sources,'cases':cases},indent=2)+'\n')
if __name__=='__main__':
 import sys
 freeze(Path(sys.argv[1]))
