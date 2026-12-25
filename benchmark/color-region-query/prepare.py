"""Independent color-predicate, 8-neighbor component oracle. No runtime imports."""
import argparse,hashlib,json
from pathlib import Path
import numpy as np
from PIL import Image
import fitz
from scipy import ndimage
SOURCES={
 'cdc-562-2.png':('https://www.cdc.gov/nchs/images/databriefs/561-570/db562-fig2.png','CDC','https://www.cdc.gov/nchs/products/databriefs/db562.htm'),
 'cdc-556-1.png':('https://www.cdc.gov/nchs/images/databriefs/551-560/db556-fig1.png','CDC','https://www.cdc.gov/nchs/products/databriefs/db556.htm'),
 'cdc-549-1.png':('https://www.cdc.gov/nchs/images/databriefs/501-550/db549-fig1.png','CDC','https://www.cdc.gov/nchs/products/databriefs/db549.htm'),
 'census.png':('https://www2.census.gov/programs-surveys/demo/tables/p60/287/figure6.png','Census','Census P60-287, figure 6'),
 'census-map.pdf':('https://www2.census.gov/geo/pdfs/maps-data/maps/reference/us_regdiv.pdf','Census','Census Regions and Divisions of the United States'),
 'census-ui.pdf':('https://www.census.gov/econ/indicators/econindex/Census_IDEA_User_Guide.pdf','Census','Census IDEA User Guide page 2, example screenshots'),
 'noaa.pdf':('https://www.weather.gov/media/erh/ta/ta2010-02.pdf','NOAA','NOAA technical attachment 2010-02 p17, figure 7'),
 'nasa.pdf':('https://science.nasa.gov/wp-content/uploads/2023/04/10.06_SMDTownhallTZSlides.pdf','NASA','NASA Science Mission Directorate town hall slides p6, color-coded science fleet'),
 'nasa-photo.png':('https://assets.science.nasa.gov/content/dam/science/psd/mars/downloadable_items/4/7/47246_1-PIA25286-InSights_Dusty_Solar_Panel.png','NASA','NASA/JPL-Caltech PIA25286 InSight solar panel'),
 'doe.png':('https://www.energy.gov/sites/default/files/styles/full_article_width/public/2022-10/EM%20Org%20Chart_10-04-2022.png?itok=MTnK0fGK','DOE','DOE EM public organization chart 2022-10-04')}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def matte(im):
 rgba=np.asarray(im.convert('RGBA'),dtype=np.uint32)
 a=rgba[:,:,3:4]
 return ((rgba[:,:,:3]*a+255*(255-a)+127)//255).astype(np.uint8)
def oracle(rgb,color,tol,minimum):
 c=np.array([int(color[i:i+2],16) for i in (1,3,5)],dtype=np.int16)
 mask=np.all(np.abs(rgb.astype(np.int16)-c)<=tol,axis=2)
 lab,n=ndimage.label(mask,structure=np.ones((3,3),np.uint8))
 counts=np.bincount(lab.ravel(),minlength=n+1)[1:]
 ids=np.flatnonzero(counts>=minimum)
 regions=[]
 if len(ids)<=128:
  slices=ndimage.find_objects(lab)
  for i in ids:
   y,x=slices[i];regions.append(dict(box_pixels=[x.start,y.start,x.stop,y.stop],pixels=int(counts[i])))
  regions.sort(key=lambda a:(a['box_pixels'][1],a['box_pixels'][0],a['box_pixels'][3],a['box_pixels'][2],a['pixels']))
 return dict(matched_pixels=int(mask.sum()),components=int(n),eligible_components=int(len(ids)),regions=regions,mask_sha256=hashlib.sha256(mask.astype(np.uint8).tobytes()).hexdigest())
def main():
 ap=argparse.ArgumentParser();ap.add_argument('source',type=Path);ap.add_argument('cases',type=Path);ap.add_argument('manifest',type=Path);a=ap.parse_args();a.cases.mkdir(exist_ok=True,parents=True)
 m=dict(sources={n:dict(url=u,family=f,credit=d,sha256=sha(a.source/n),rights='Official federal publication, government authored; evaluate only, no external rasters redistributed') for n,(u,f,d) in SOURCES.items()},cases=[])
 def add(id,src,im,queries,recipe,category='real'):
  path=a.cases/(id+'.png');im.save(path);rgb=matte(im)
  for label,coord,tol,k in queries:
   if isinstance(coord,str):color=coord;sample=None
   else:
    # User-like point selected visually on the displayed preview. No
    # truth shape/count used to pick it. Read decoded native pixel.
    px,py,pw,ph=coord;x=min(im.width-1,round(px*im.width/pw));y=min(im.height-1,round(py*im.height/ph))
    sample=[x,y];color='#'+''.join(f'{v:02x}' for v in rgb[y,x])
   truth=oracle(rgb,color,tol,k)
   m['cases'].append(dict(id=id+'-'+label,image=id+'.png',source=src,category=category,size=list(im.size),sha256=sha(path),recipe=recipe,color=color,sample=sample,tolerance=tol,min_pixels=k,truth=truth))
 def png(id,src,q,category='real'):
  # Keep original decoded dimensions and alpha. Re-save without metadata
  # to a reproducible still PNG; exact visible pixels unchanged.
  im=Image.open(a.source/src);im.load();add(id,src,im,q,{'decode':'PNG, no resize'},category)
 def pdf(id,src,page,q,crop=None):
  doc=fitz.open(a.source/src);p=doc[page-1];scale=min(1200/p.rect.width,1200/p.rect.height)
  r=p.get_pixmap(matrix=fitz.Matrix(scale,scale),alpha=False);im=Image.frombytes('RGB',(r.width,r.height),r.samples)
  if crop:im=im.crop(crop)
  add(id,src,im,q,dict(page=page,max_side=1200,crop=crop))
 png('bar','cdc-562-2.png',[('navy',(280,89,950,657),0,16),('green',(587,89,950,657),0,16),('absent','#ff00ff',0,1)])
 png('map','cdc-556-1.png',[('navy',(478,598,950,718),0,16),('grayblue',(478,621,950,718),1,16)])
 png('line','cdc-549-1.png',[('green',(670,327,950,658),6,16)])
 png('poverty','census.png',[('recession',(749,113,950,588),2,16),('orange',(580,240,950,588),12,16)])
 pdf('regions','census-map.pdf',1,[('west',(730,500,950,735),2,16),('midwest',(751,500,950,735),2,16)])
 pdf('ui','census-ui.pdf',2,[('red-arrow',(525,399,928,1200),20,8)])
 pdf('hail','noaa.pdf',17,[('pink',(80,387,580,750),12,16),('yellow',(80,352,580,750),8,16)])
 pdf('fleet','nasa.pdf',6,[('turquoise',(910,377,950,534),12,8),('purple',(910,362,950,534),12,16)])
 png('org','doe.png',[('green',(266,91,596,750),1,16),('gray',(89,757,1350,1697),2,16)])
 png('photo','nasa-photo.png',[('dust',(640,200,750,750),8,32)],'real-photo-challenge')
 # Deterministic controls, independently calculated from decoded pixels.
 im=Image.new('RGB',(30,22),'white');p=im.load()
 for x,y in [(1,1),(2,2),(3,3),(10,4),(11,4),(12,4),(10,5),(12,5),(10,6),(11,6),(12,6)]:
  p[x,y]=(12,34,56)
 p[20,10]=(17,29,61);p[21,10]=(18,29,61)
 add('diagonal-hole','controlled',im,[('exact','#0c2238',0,1),('tolerance','#0c2238',5,1),('filtered','#0c2238',5,4),('absent','#ff00ff',0,1)],{},'controlled')
 im=Image.new('RGBA',(8,2),(255,0,0,0));p=im.load()
 for x,rgba in enumerate([(255,0,0,255),(255,0,0,0),(255,0,0,128),(0,0,0,128),(255,255,255,255),(1,2,3,0),(0,255,0,255),(255,0,0,1)]):p[x,0]=rgba
 add('alpha','controlled',im,[('red','#ff0000',0,1),('white','#ffffff',0,1),('half','#ff7f7f',0,1),('hidden','#010203',0,1)],{},'controlled')
 im=Image.new('P',(9,3));im.putpalette([0,255,0,255,255,255,128,10,20]+[0]*759);im.putdata([0,1,2]*9);im.info['transparency']=bytes([0,255,128])
 add('palette','controlled',im,[('white','#ffffff',0,1),('hidden','#00ff00',0,1)],{},'controlled')
 im=Image.new('RGB',(40,40),'white');p=im.load()
 for y in range(0,40,2):
  for x in range(0,40,2):p[x,y]=(0,0,0)
 add('many','controlled',im,[('cap','#000000',0,1),('filtered','#000000',0,2)],{},'controlled')
 im=Image.new('RGB',(1,4),(19,20,21));add('thin','controlled',im,[('all','#131415',0,1),('max-tolerance','#000000',255,1)],{},'controlled')
 a.manifest.write_text(json.dumps(m,indent=2)+'\n')
if __name__=='__main__':main()
