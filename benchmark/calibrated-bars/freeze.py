import json,hashlib
from pathlib import Path
from PIL import Image,ImageDraw
import numpy as np,cv2
rows=[]
def add(id,family,axis,plot,ticks,centers,vals,labels,source,kind='real_positive'):
 path=Path(id+'.png')
 assert path.exists(),path
 assert len(centers)==len(vals)==len(labels)
 rows.append(dict(id=id,family=family,kind=kind,file=path.name,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),size=list(Image.open(path).size),axis=axis,plot=plot,ticks=ticks,slots=[dict(center=c,value=v,label=l) for c,v,l in zip(centers,vals,labels)],source=source))
cdc='https://www.cdc.gov/nchs/products/databriefs/'
sc='https://www150.statcan.gc.ca/n1/pub/89-652-x/89-652-x2015008-eng.htm'
ons='https://www.ons.gov.uk/peoplepopulationandcommunity/populationandmigration/internationalmigration/bulletins/longterminternationalmigrationprovisional/yearendingdecember2025'
eia='https://www.eia.gov/totalenergy/data/annual/pdf/aer.pdf'
justice='https://assets.publishing.service.gov.uk/media/6b255c21e5a4867a05ed29b5/JiN_Pocketbook_2026-12-18.pdf'
add('cdc545-f1','cdc','y',[80,89,936,563],[[562,0],[359.5,15],[89.5,35]],[190,402,615,827],[31.7,25.2,7.7,6.7],['Any allergic condition','Seasonal allergy','Eczema','Food allergy'],cdc+'db545.htm table Figure 1')
add('cdc545-f2','cdc','x',[186,83,929,466],[[186.5,0],[504.5,15],[928,35]],[113,138,181,206,230,255,298,321,343,367,410,433],[20.7,29.5,24.3,27.7,25.5,21.7,17.2,24.4,28.5,16.5,24.8,28.1],['Men','Women','18–44','45–64','65–74','75+','Asian non-Hispanic','Black non-Hispanic','White non-Hispanic','Hispanic','Metropolitan','Nonmetropolitan'],cdc+'db545.htm table Figure 2')
add('cdc555-f1','cdc','x',[381,170,1884,816],[[381.5,0],[1132.5,30],[1883.5,60]],[219,311,357,424,470,516,562,629,675,722,768],[47.2,52.3,42.4,54,49.8,44.6,38.4,49.2,47.9,43.8,41.4],['Total','Men','Women','18–34','35–49','50–64','65+','White non-Hispanic','Asian non-Hispanic','Hispanic','Black non-Hispanic'],cdc+'db555.htm table Figure 1')
provs=['NL','PEI','NS','NB','QC','ON','MB','SK','AB','BC']
add('statcan-f2','statcan','x',[163,99,620,474],[[163.5,-400],[254.5,0],[619.5,1600]],[113,123,150,161,188,198,225,236,262,273,300,310,337,348,375,385,412,422,449,460],[109,-1,465,8,272,-13,-179,-16,1095,-1,-138,-13,1096,41,1126,74,1291,32,1351,18],[f'{p} {c}' for p in provs for c in ['primary','other']],sc+' data table Chart 2')
add('statcan-f3','statcan','y',[30,109,628,372],[[371.5,0],[240.5,20],[109.5,40]],[73,107,192,227,312,347,431,466,551,586],[4,17,2,32,5,33,6,37,10,35],[f'quintile {q} {c}' for q in range(1,6) for c in ['not weekly','weekly']],sc+' data table Chart 3')
add('ons-f11','ons','y',[57,149,665,353],[[352.5,0],[285.5,20000],[149.5,60000]],[86,119,151,208,240,272,329,361,394,450,482,514,572,604,637],[21000,51000,3000,3000,42000,1000,0,0,18000,3000,9000,7000,4000,13000,2000],[f'{p} {c}' for p in ['Indian','Chinese','Ukrainian','Pakistani','Nigerian'] for c in ['work','study','other']],ons+' Figure 11 downloadable CSV')
add('eia-page24','eia','y',[149,643,684,986],[[985,0],[813.5,60],[643,120]],[216,349,483,617],[78.096,28.587,10.356,97.301],['Production','Imports','Exports','Consumption'],eia+' page 24 lower-left, page 25 Table 1.1 2011P')
add('justice-page19','justice','y',[474,345,709,581],[[580,0],[496.5,500000],[412.5,1000000]],[486,513,540,566,593,620,647,674],[1291142,1323750,727438,980474,901278,1058964,1091032,1202109],[str(y) for y in range(2018,2026)],justice+' PDF page 19, 2018–2025 table only')
add('justice-page20','justice','y',[436,316,709,540],[[539,0],[449.5,100000],[316.5,250000]],[451,483,514,545,576,607,639,671],[213119,233112,225102,249045,203931,235386,246419,242976],[str(y) for y in range(2018,2026)],justice+' PDF page 20, 2018–2025 table only')
add('statcan-f4','statcan','x',[225,98,622,527],[[225.5,0],[423.5,50],[621.5,100]],[],[],[],sc+' stacked Chart 4','real_negative')
add('eia-page24','eia','y',[894,203,1439,554],[[553,0],[378.5,60],[204,120]],[],[],[],eia+' upper-right stacked plot','real_negative')
rows[-1]['id']='eia-stacked'
add('eia-page24','eia','y',[149,203,775,547],[[546,0],[374.5,60],[204,120]],[],[],[],eia+' upper-left line plot','real_negative')
rows[-1]['id']='eia-line'
add('owid','owid','x',[215,103,751,553],[[219,0]],[],[],[],'https://ourworldindata.org/grapher/total-wealth-by-asset-group?time=2014&country=~OWID_WRL no numeric ticks','real_negative')
# Controls have known source values and independently drawn ticks, not real charts.
for axis in ['x','y']:
 for variant in ['plain','labels','grid','signed','stacked','line','scatter','blank','log','offscreen']:
  w,h=600,440
  base=300 if variant=='signed' else 90
  # common value-x image, screen value increasing right; transpose for vertical, reverse value dimension for upward axis.
  a=Image.new('RGB',(w,h),'white');d=ImageDraw.Draw(a)
  left,top,right,bottom=60,50,560,390
  ticks=[[base,0],[base+150,30],[base+300,60]]
  if variant=='signed':ticks=[[100,-40],[300,0],[500,40]]
  if variant=='log':ticks=[[90,1],[240,10],[390,100]]
  d.line((base,top,base,bottom),fill=(45,45,45),width=1)
  centers=[85,145,205,265,325]
  values=[12,20,33,47,58] if variant!='signed' else [-25,-10,12,24,39]
  colors=[(29,95,165),(29,95,165),(50,130,81),(50,130,81),(29,95,165)]
  if variant=='grid':
   for x in [140,190,240,290,340,390,440,490]:d.line((x,top,x,bottom),fill=(190,190,190),width=1)
  if variant in ('plain','labels','grid','signed','stacked','offscreen','log'):
   for i,(y,v,c) in enumerate(zip(centers,values,colors)):
    end=base+round(v*5)
    if variant=='offscreen' and i==3:end=right+30
    d.rectangle((min(base,end),y-12,max(base,end)-1,y+11),fill=c)
    if variant=='labels':d.text((max(base,end)+7,y-6),str(v),fill='black')
    if variant=='stacked':d.rectangle((end,y-12,end+30,y+11),fill=(190,80,20))
  elif variant=='line':d.line([(base+15,85),(220,145),(160,205),(350,265),(400,325)],fill=(20,110,180),width=3)
  elif variant=='scatter':
   for y,v in zip(centers,values):d.ellipse((base+v*5-4,y-4,base+v*5+4,y+4),fill=(20,110,180))
  if axis=='y':
   a=a.transpose(Image.Transpose.ROTATE_90)
   plot=[top,w-right,bottom,w-left]
   ticks=[[w-x,v] for x,v in ticks]
   slots=centers
  else:plot=[left,top,right,bottom];slots=centers
  id=f'controlled-{axis}-{variant}';a.save(id+'.png')
  good=variant in ['plain','labels','grid','signed']
  add(id,'controlled',axis,plot,ticks,slots if good else [],values if good else [],[str(i) for i in range(5)] if good else [],'generated deterministic PIL control '+variant,'controlled_positive' if good else 'controlled_negative')
Path('freeze.json').write_text(json.dumps({'cases':rows},indent=2)+'\n')
print({k:sum(r['kind']==k for r in rows) for k in set(r['kind'] for r in rows)})
