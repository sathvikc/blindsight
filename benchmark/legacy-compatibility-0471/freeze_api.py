from pathlib import Path
import json,hashlib
from collections import deque
from PIL import Image
import numpy as np
P=Path('inputs');f=json.loads(Path('real-freeze.json').read_text());sha=lambda b:hashlib.sha256(b).hexdigest()
im=Image.open(P/'govuk-default.png').convert('RGB');at=(50,40);v=im.getpixel(at);im.putpixel(at,((v[0]+1)%256,v[1],v[2]));im.save(P/'ordinary-edited.png')
large=Image.new('RGBA',(2001,2000),(17,34,51,255));large.save(P/'rgba-ok.png');large.putpixel((0,0),(17,34,51,0));large.save(P/'rgba-outside.png')
for id,a in [('vertical',np.array([[[17,34,51]],[[17,34,51]],[[0,0,0]],[[17,34,51]]],np.uint8)),('horizontal',np.array([[[17,34,51],[17,34,51],[0,0,0],[17,34,51]]],np.uint8))]:Image.fromarray(a).save(P/(id+'.png'))
plans=[]
def pair(id,a,b,opts,expected,old_legacy_error=False):plans.append({'id':id,'tool':'compare_pixel_changes','files':[a,b],'options':opts,'expected':expected,'old_legacy_error':old_legacy_error})
def conn(id,file,color,points,tolerance=0,legacy_error=False,current_error=False,legacy_wrong_geometry=False):
 a=np.array(Image.open(P/file).convert('RGB'));h,w=a.shape[:2];c=tuple(int(color[i:i+2],16) for i in (1,3,5));mask=np.all(np.abs(a.astype(np.int16)-np.array(c,np.int16))<=tolerance,axis=2);members={};groups=[];seeds=[]
 for x,y in points:
  if not mask[y,x]:seeds.append({'point':[x,y],'matches_color':False,'group':None});continue
  if (x,y) not in members:
   gid=len(groups)+1;queue=deque([(x,y)]);members[x,y]=gid;seen=[]
   while queue:
    xx,yy=queue.popleft();seen.append((xx,yy))
    for dy in (-1,0,1):
     for dx in (-1,0,1):
      X,Y=xx+dx,yy+dy
      if 0<=X<w and 0<=Y<h and mask[Y,X] and (X,Y) not in members:members[X,Y]=gid;queue.append((X,Y))
   xs,ys=zip(*seen);groups.append({'group':gid,'matched_pixels':len(seen),'box_pixels':[min(xs),min(ys),max(xs)+1,max(ys)+1]})
  seeds.append({'point':[x,y],'matches_color':True,'group':members[x,y]})
 plans.append({'id':id,'tool':'measure_color_connectivity','files':[file],'options':{'color':color,'points':points,'tolerance':tolerance},'expected':{'status':'measured','groups':groups,'seeds':seeds},'old_legacy_error':legacy_error,'old_current_error':current_error,'legacy_wrong_geometry':legacy_wrong_geometry})
for t in (None,0,1,16):pair('large-'+str(t),'uswds4k.png','uswds4k-edited.png',{'crop':f['crop'],**({'channel_tolerance':t} if t is not None else {})},{'status':'compared','changed_pixels':1 if t in (None,0) else 0},True)
pair('large-reverse','uswds4k-edited.png','uswds4k.png',{'crop':f['crop']},{'status':'compared','changed_pixels':1},True)
pair('large-full-cap','uswds4k.png','uswds4k-edited.png',{}, {'status':'abstain','reason':'input_cap'})
pair('large-crop-cap','uswds4k.png','uswds4k-edited.png',{'crop':[0,0,1,1]}, {'status':'abstain','reason':'crop_cap'})
pair('ordinary-exact','govuk-default.png','ordinary-edited.png',{}, {'status':'compared','changed_pixels':1})
pair('ordinary-crop','govuk-default.png','ordinary-edited.png',{'crop':[0,0,.1,.1]}, {'status':'compared','changed_pixels':1})
crop=[100/2001,100/2000,103/2001,103/2000];pair('alpha-first-refused','rgba-outside.png','rgba-ok.png',{'crop':crop},{'status':'abstain','reason':'nonopaque_image','reason_source':'first'});pair('alpha-second-refused','rgba-ok.png','rgba-outside.png',{'crop':crop},{'status':'abstain','reason':'nonopaque_image','reason_source':'second'},True)
conn('single-hit','one.png','#112233',[[0,0],[0,0]],legacy_error=True,current_error=True);conn('single-miss','one.png','#ffffff',[[0,0]])
conn('edge','edge.png','#112233',[[0,1],[1,1],[0,0]],legacy_wrong_geometry=True)
conn('vertical','vertical.png','#112233',[[0,3],[0,0],[0,2],[0,1]])
conn('horizontal','horizontal.png','#112233',[[3,0],[0,0],[2,0],[1,0]])
conn('actual-govuk','govuk-default.png','#0f7a52',[[35,35],[39,39],[190,60],[0,0]])
conn('actual-uswds','uswds-0-0.png','#005ea2',[[40,570],[45,575],[115,580],[0,0]])
# Other native tools unchanged, representative same small/large scope and exact direct region provenance.
for tool,opts in [('measure_color_regions',{'color':'#005ea2','crop':f['crop']}),('measure_color_palette',{'crop':f['crop']}),('measure_color_regions_batch',{'queries':[{'color':'#005ea2','crop':f['crop']},{'color':'#010203','crop':f['crop']}]}),('measure_color_runs',{'color':'#0f7a52','axis':'rows','positions':[35],'span':[30,204]})]:
 plans.append({'id':tool,'tool':tool,'files':['govuk-default.png' if tool=='measure_color_runs' else 'uswds4k.png'],'options':opts,'expected':{}})
Path('api-freeze.json').write_text(json.dumps({'real_freeze_sha256':sha(Path('real-freeze.json').read_bytes()),'files':{x.name:sha(x.read_bytes()) for x in P.glob('*.png')},'plans':plans},indent=2)+'\n');print(len(plans),'frozen actual plans')
