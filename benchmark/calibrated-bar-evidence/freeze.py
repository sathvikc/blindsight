"""Freeze real charts, caller measurements and controlled cases prior to scoring."""
from pathlib import Path
from hashlib import sha256
import sys,json
from PIL import Image,ImageDraw
import fitz
import numpy as np

raw,out=map(Path,sys.argv[1:3]);out.mkdir(parents=True,exist_ok=True)
HERE=Path(__file__).resolve().parent
digest=lambda f:sha256(f.read_bytes()).hexdigest()
sources=[]; cases=[]
cdc='https://www.cdc.gov/nchs/'
usda='https://www.ers.usda.gov/'
uk='https://www.gov.uk/government/statistics/'
transport=uk+'transport-and-environment-statistics-2023/transport-and-environment-statistics-2023'
railpage=uk+'light-rail-and-tram-statistics-england-year-ending-march-2024/light-rail-and-tram-statistics-england-year-ending-march-2024'
rights={'CDC':'https://www.cdc.gov/nchs/products/citations.htm','USDA':'https://www.nal.usda.gov/programs/speccoll','DfT':'https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/'}
def source(name,agency,url,page,render):
    ext='svg' if render=='svg1200' else 'png'
    f=raw/(name+'.'+ext)
    if render=='svg1200':
        with fitz.open(str(f)) as d:
            p=d[0];pix=p.get_pixmap(matrix=fitz.Matrix(1200/p.rect.width,1200/p.rect.width),alpha=False)
            im=Image.frombytes('RGB',(pix.width,pix.height),pix.samples)
    else:
        im=Image.open(f).convert('RGB')
        if render=='half': im=im.resize((im.width//2,im.height//2),Image.Resampling.LANCZOS)
    dest=out/(name+'.png');im.save(dest)
    sources.append(dict(id=name,agency=agency,source_url=url,source_sha256=digest(f),source_file=f.name,page=page,rights=rights[agency],license='OGL 3.0' if agency=='DfT' else 'US government publication; no third-party credit in chart',render=render,raster_sha256=digest(dest),width=im.width,height=im.height))
    return im

def bar(name,im,kind,axis,plot,ticks,band,sample,value,rounding=0.1,declared='linear-solid',expected='measure',color=None,base=None):
    # ticks are independently picked visible tick centers; band and sample within fill, not endpoint.
    if color is None: color='#%02x%02x%02x'%im.getpixel(sample)
    cases.append(dict(id=name,source=kind,chart=im.filename if hasattr(im,'filename') and im.filename else kind,axis=axis,plot=plot,ticks=ticks,band=band,sample=sample,color=color,value=value,rounding=rounding,declared=declared,expected=expected,baseline=base if base is not None else (ticks[0][0] if ticks else None)))

def add_set(n,agency,url,page,render,axis,plot,ticks,rows,rounding=.1):
    im=source(n,agency,url,page,render)
    for label,band,sample,value,declared,expected in rows:
        bar(n+'-'+label,im,n,axis,plot,ticks,band,sample,value,rounding,declared,expected)
    return im

V=lambda label,x,sample,value,declared='linear-solid',expected='measure': (label,x,sample,value,declared,expected)
add_set('cdc546','CDC',cdc+'images/databriefs/501-550/db546-fig1.png',cdc+'products/databriefs/db546.htm','native','y',[80,90,936,523],[[521.5,0],[91.5,30]],[
 V('any',[150,226],(185,450),29.5),V('seasonal',[365,437],(400,450),20.6),V('eczema',[575,651],(610,450),12.7),V('food',[790,865],(825,480),5.3)])
add_set('cdc537','CDC',cdc+'images/databriefs/501-550/db537-fig2.png',cdc+'products/databriefs/db537.htm','native','x',[269,85,922,553],[[270.5,0],[920.5,35]],[
 V(str(i),[y-9,y+9],(350,y),v) for i,(y,v) in enumerate(zip([120,171,223,275,364,416,467,519],[12.1,26.5,26.2,31.3,25.8,24.2,26.2,29.0]))])
add_set('cdc559','CDC',cdc+'images/databriefs/551-560/db559-fig2.png',cdc+'products/databriefs/db559.htm','native','x',[184,83,927,465],[[185.5,0],[925.5,70]],[
 V(str(i),[y-5,y+5],(350,y),v) for i,(y,v) in enumerate(zip([111,149,179,219,249,279,309,347,377,407,438],[54.8,58.2,51.7,52.2,50.1,54.5,63.5,61.5,51.4,54.3,57.6]))])
# Half-resolution study; coordinate picks below refer to the explicitly rendered half-size raster.
food=add_set('food','USDA',usda+'media/21923/58350-chart-image-file.png',usda+'data-products/chart-gallery/58350','half','y',[85,168,995,679],[[677.5,0],[169.5,4.5]],[
 V('housing',[335,375],(350,600),4.1),V('medical',[520,560],(540,600),2.9),V('food',[705,745],(725,600),2.6),V('transport',[890,930],(910,650),1.0),
 V('hatch',[150,190],(160,600),2.8,'hatched','abstain')])
# The selected light green bars have independently listed values in the ERS article.
# Confidence overlay is permitted only with caller-assured visible fill endpoints.
u=add_set('usda','USDA',usda+'media/28586/108925-chart-image-file.png',usda+'data-products/charts-of-note/108925','half','y',[78,193,1006,526],[[524.5,0],[194,30]],[
 V(str(i),[x-7,x+7],(x-5,510),v) for i,(x,v) in enumerate(zip([110,192,287,382,478,574,669,764,859,954],[11.1,23.3,21.7,21.0,18.4,18.0,16.9,15.6,8.0,5.4]))])
# DfT published copy has no second labeled tick in the grouped percentages chart.
im=source('uk5','DfT','https://assets.publishing.service.gov.uk/media/65294a0e6b6fbf0014b7563e/08-image-8.svg',transport,'svg1200')
bar('uk5-no-ticks',im,'uk5','y',[30,80,1170,562],[],[110,150],(130,350),75,1,'linear-solid','abstain')
im=source('uk4','DfT','https://assets.publishing.service.gov.uk/media/65294a016b6fbf0014b7563d/07-image-7.svg',transport,'svg1200')
bar('uk4-stacked',im,'uk4','x',[236,91,1125,326],[],[117,143],(400,130),72,1,'stacked','abstain')
im=source('uk','DfT','https://assets.publishing.service.gov.uk/media/652949df6b6fbf000db75635/05-image-5.svg',transport,'svg1200')
bar('uk-line',im,'uk','y',[120,49,938,691],[[690.5,0],[49,300]],[300,320],(310,229),None,1,'line','abstain')
im=source('rail','DfT','https://assets.publishing.service.gov.uk/media/66e844adc069f68b7681bb9d/DfT-Chart2-LRTPassengerJourneysBySystem.svg',railpage,'svg1200')
# Chart 2 narrative names first/last values; Table 1 also lists intermediate values not selected before freeze. The first lies beyond the final tick.
bar('rail-blackpool',im,'rail','x',[424,144,980,705],[[425,0],[925,90]],[652,688],(439,675),4.7)
bar('rail-dlr-outside',im,'rail','x',[424,144,980,705],[[425,0],[925,90]],[160,195],(500,175),98.9,0.1,'linear-solid','abstain')
# Synthetic controls, known exact axis/shape. Draw using half-open rectangles.
def synthetic(n,rects,axis='y',plot=[20,20,200,180],ticks=[[180,0],[20,80]],band=[70,100],declared='linear-solid',value=None,expected='abstain'):
    im=Image.new('RGB',(220,200),'white');dr=ImageDraw.Draw(im)
    for (l,t,r,b),c in rects: dr.rectangle((l,t,r-1,b-1),fill=c)
    f=out/(n+'.png');im.save(f)
    sources.append(dict(id=n,agency='synthetic',raster_sha256=digest(f),width=220,height=200,render='Pillow authored'))
    bar(n,im,n,axis,plot,ticks,band,(75,170),value,.1,declared,expected,color='#2266aa')
blue='#2266aa'
synthetic('syn-linear',[([65,80,105,180],blue)],value=50,expected='measure')
synthetic('syn-truncated',[([65,80,105,180],blue)],ticks=[[180,40],[20,80]],value=65,expected='measure')
synthetic('syn-reversed',[([65,20,105,100],blue)],ticks=[[20,20],[180,100]],value=60,expected='measure')
synthetic('syn-absent',[])
synthetic('syn-detached',[([65,70,105,100],blue)])
synthetic('syn-duplicate',[([65,80,105,180],blue),([70,30,100,50],blue)])
synthetic('syn-near-colors',[([65,80,105,180],'#2266b3')])
synthetic('syn-tiny',[([65,177,105,180],blue)])
synthetic('syn-short-calibration',[([65,80,105,180],blue)],ticks=[[180,0],[170,80]])
synthetic('syn-equal-calibration',[([65,80,105,180],blue)],ticks=[[180,0],[180,80]])
synthetic('syn-malformed',[([65,80,105,180],blue)],ticks=[[180,0],[20,'not-a-number']])
synthetic('syn-log',[([65,80,105,180],blue)],declared='log')
synthetic('syn-stacked',[([65,110,105,180],blue),([65,80,105,110],'#ff7744')],declared='stacked')
synthetic('syn-multipanel',[([65,80,105,180],blue)],declared='multipanel')
synthetic('syn-3d',[([65,80,105,180],blue)],declared='perspective')
synthetic('syn-floating',[([65,70,105,150],blue)],declared='floating')
manifest={'sources':sources,'cases':cases,'versions':{'pillow':Image.__version__,'mupdf':fitz.VersionBind}}
(HERE/'freeze.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(len(sources),len(cases))
