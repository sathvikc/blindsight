import hashlib,json
from pathlib import Path
from PIL import Image,ImageDraw
import numpy as np
sources=json.loads(Path('sources.json').read_text())
plans=[]
def add(id,source,color,points,basis,tolerance=0,kind='real'):
    # Keep order and duplicates, no point correction from a measured mask.
    assert 1<=len(points)<=32
    plans.append(dict(id=id,source=source,color=color,tolerance=tolerance,points=points,basis=basis,kind=kind))
def points(name):
    return json.loads(Path(name+'-anchors.json').read_text())
def px(a):
    return [p['point'] for p in a['points']]
mz=points('maze')
mazepoints=[p for a in mz for p in px(a)[::2]]+[[10,10],[94,82],[50,200],[50,300]]
add('maze-gray','maze','#333333',mazepoints,'Two preselected authored stroke fractions per known SVG wall; four fixed control positions.')
for name,rgb,color in [('red','rgb(232, 42, 42)','#e82a2a'),('purple','rgb(142, 0, 219)','#8e00db'),('green','rgb(0, 182, 32)','#00b620'),('teal','rgb(0, 161, 122)','#00a17a')]:
    pts=[p for a in points('mtr') if a['stroke']==rgb for p in px(a)]+[[0,0],[1999,1599]]
    add('mtr-'+name,'mtr',color,pts,'Same authored SVG stroke RGB: fixed path/legend fractions, plus corner nonmatching controls; no transit identity.')
tr=points('trace')
for j,rows in enumerate([tr[:22],tr[22:]],1):
    anchors=[px(a)[0] for a in rows]
    # Added two other fixed interior anchors for the first two eligible vector paths.
    for a in rows:
        if len(px(a))>1 and len(anchors)<28:anchors.extend(px(a)[1:])
    add('trace-'+str(j),'trace','#0a0a0a',anchors[:28]+[[500,300],[500,680]],'Authored black fill opacity .96 on white implies about RGB10; fixed vector interior probes. Two visual-region controls.',1)
# Fixed preview point coordinates laid down visually before component/oracle runs.
# Preview 933x700 for native 1024x768. Transform each coordinate without color-adaptive search.
land_preview=[(205,160),(160,125),(317,388),(304,455),(520,300),(525,415),(654,171),(790,166),(350,64),(585,425),(805,452),(914,505),(850,665),(2,2),(220,135),(565,215),(600,186),(450,128),(760,307),(860,238),(410,390),(430,110),(230,260),(915,550)]
landpts=[[int(x*1024/933),int(y*768/700)] for x,y in land_preview]
add('land-white','land','#ffffff',landpts,'Manual fixed preview-land and water points, query exact white mask samples; no geographic truth beyond displayed approximate raster.')
add('land-black','land','#000000',landpts,'Same fixed coordinates, exact black; includes internal lakes/seas/water and land controls.')
# Preview 1000x667 for stride-sampled 1386x924 mask.
mask_preview=[(490,122),(495,240),(489,315),(504,511),(716,490),(394,370),(560,451),(580,466),(621,523),(653,306),(631,348),(447,397),(401,500),(265,510),(299,550),(180,488),(100,100),(800,400),(500,50),(588,466),(0,0),(999,666)]
maskpts=[[int(x*1386/1000),int(y*924/667)] for x,y in mask_preview]
for name,color in [('brown','#aa6600'),('green','#00ff00'),('black','#000000'),('gray','#aaaaaa')]:
    add('mask-'+name,'mask',color,maskpts,'Manual fixed preview points of sampled published class mask, including disconnected visible patches, occlusions and nonmatching controls.')
# Author-derived wrong connection and occlusion; edits are not actual published defects.
im=Image.open('rasters/maze.png').convert('RGB')
cut=im.copy();ImageDraw.Draw(cut).rectangle((26,200,76,225),fill='white');cut.save('rasters/maze-cut.png')
join=im.copy();ImageDraw.Draw(join).rectangle((44,75,130,89),fill='#333333');join.save('rasters/maze-join.png')
for id,source in [('maze-cut','maze-cut'),('maze-join','maze-join')]:
    add(id,source,'#333333',mazepoints,'Explicit white occlusion on original left vertical wall or gray bridge across top entrance, same seeds. Control not actual source defect.',kind='controlled_source')
# Hand-authored digital-topology controls, independent from candidate/oracle.
im=Image.new('RGB',(32,32),'white');d=ImageDraw.Draw(im)
d.rectangle((2,2,20,20),outline='#112233',width=1)
d.point((8,8),fill='#112233');d.point((9,9),fill='#112233')
d.point((11,11),fill='#112234');d.point((12,12),fill='#112233')
d.rectangle((25,2,29,4),fill='#112233')
im.save('rasters/control.png')
cp=[[2,2],[20,20],[8,8],[9,9],[11,11],[12,12],[25,2],[29,4],[0,0],[2,2],[31,31],[10,10],[4,4]]
add('control-exact','control','#112233',cp,'Outer ring vs enclosed distinct islands; 8-neighbor diagonal pair; near-color excluded, wrong-color points, boundaries, repeats.',kind='synthetic')
add('control-tol1','control','#112233',cp,'Same authored topology and inclusive per-channel tolerance 1; near-color included but still no gap fill.',1,kind='synthetic')
add('control-absent','control','#ff00ff',cp,'No seed matches absent color; not a negative same-group answer.',kind='synthetic')
# 160 disjoint same-color dots, existing bbox cap, chosen anchors before measurement.
im=Image.new('RGB',(40,16),'white');d=ImageDraw.Draw(im)
for y in range(0,16,2):
    for x in range(0,40,2):d.point((x,y),fill='#112233')
im.save('rasters/cap.png')
add('control-cap','cap','#112233',[[0,0],[38,14],[18,6],[1,0],[2,0],[38,14]],'160 isolated dots and repeated seeds above the old complete-region cap.',kind='synthetic')
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
raster={str(p):dict(size=list(Image.open(p).size),sha256=sha(p)) for p in sorted(Path('rasters').glob('*.png'))}
for p in plans:
    w,h=raster['rasters/'+p['source']+'.png']['size']
    assert all(0<=x<w and 0<=y<h for x,y in p['points'])
out={'sources':sources,'raster_preparation':{'mask':'stride-four samples [::4,::4] exact RGB, separate raster','land':'opaque RGBA converted losslessly to RGB, native size','svg':'offline Chrome156, white canvas, trace 1024×683, maze950×598, MTR2000×1600'},
     'anchor_hashes':{str(p):sha(p) for p in sorted(Path('.').glob('*-anchors.json'))},'rasters':raster,'plans':plans}
Path('freeze.json').write_text(json.dumps(out,indent=2)+'\n')
print(len(plans),'plans',sum(len(p['points']) for p in plans),'seed queries; 5 independent published sources')
