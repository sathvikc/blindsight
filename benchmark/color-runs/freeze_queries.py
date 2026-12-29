"""Freeze caller-selected native strips from authored vector/DOM geometry, before pixel evaluation."""
import json,hashlib
from pathlib import Path
from PIL import Image

def evenly(start,end,n):return [round(start+i*(end-start)/(n-1)) for i in range(n)]
def p(name,source,axis,color,span,positions,basis,primary=True):
    return dict(id=name,source=source,axis=axis,color=color,tolerance=0,span=span,positions=positions,source_basis=basis,primary=primary)
plans=[
 p('energy-red','energy','columns','#dd4444',[100,630],evenly(155,818,32),'Published energy plot rect x150..950,y100..630; actual selected path stroke rgb(221,68,68), bounds x149.7..823.8.'),
 p('temperature-red','temperature','columns','#ff0000',[17,547],evenly(108,696,32),'Source plot x96..737,y17..547; actual red path bounds x105.5..699.3; source legend may contain same color.'),
 p('line-blue','line','columns','#4f81bd',[21,570],evenly(60,670,32),'Source path262 stroke rgb(79,129,189), bbox x56.8..675.3,y112.7..477.8; plot base y569.1; same-color marks may overlap.'),
 p('circuit-blue','circuit','rows','#0000ff',[0,1200],evenly(110,430,32),'Multiple author-declared blue paths in independent electrical diagram. Preserve all intervals, no vector identity.'),
 p('bulma-row-lines','bulma-full','columns','#dbdbdb',[0,1071],evenly(3,956,32),'Published standings table exact CSS; 198 authored cells declare 1px bottom borders rgb(219,219,219), plus 11 2px edges and other styles.'),
 p('bulma-tiny','bulma','rows','#dbdbdb',[0,124],evenly(2,80,16),'Small authored bordered table, four cells declare 1px rgb(219,219,219) border; correlated same UI source.',False),
 p('absent-color','energy','columns','#ff00ff',[100,630],evenly(155,818,8),'Explicit color absent from authored SVG palette; still check raster, no absence beyond this color/strip.',False),
 p('white-background','energy','columns','#ffffff',[100,630],evenly(155,818,8),'Explicit white plot fill; multiple interruptions may occur, no semantic series.',False),
 p('run-cap','alternating','rows','#0000ff',[0,320],[0],'Authored 1×320 alternating blue and white; 160 runs intentionally exceed old component cap.',False),
 p('single-pixel','single','columns','#0000ff',[0,1],[0,0],'Authored 1×1 blue pixel, repeated strip order control.',False),
]
# Authored controls, independent of any measured result.
im=Image.new('RGB',(320,1),'white')
for x in range(0,320,2):im.putpixel((x,0),(0,0,255))
im.save('rasters/alternating.png');Image.new('RGB',(1,1),(0,0,255)).save('rasters/single.png')
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
source={str(x):sha(x) for x in sorted(Path('inputs').glob('*'))}
vectors={str(x):sha(x) for x in sorted(Path('.').glob('*-vector.json'))}
rasters={str(x):{'sha256':sha(x),'size':list(Image.open(x).size)} for x in sorted(Path('rasters').glob('*.png'))}
Path('freeze.json').write_text(json.dumps(dict(source_sha256=source,vector_sha256=vectors,rasters=rasters,plans=plans),indent=2)+'\n')
for p in plans:
 w,h=rasters['rasters/'+p['source']+'.png']['size'];fixed,variable=(w,h) if p['axis']=='columns' else (h,w)
 assert all(0<=x<fixed for x in p['positions']) and 0<=p['span'][0]<p['span'][1]<=variable
 print(p['id'],len(p['positions']),p['span'])
