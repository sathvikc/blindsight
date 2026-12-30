from pathlib import Path
from zipfile import ZipFile
from PIL import Image
import io,json,hashlib,numpy as np
root=Path('.');sha=lambda b:hashlib.sha256(b).hexdigest()
plans=[]
def case(id,f,color,src,kind,**extra):
 im=Image.open(f);plans.append(dict(id=id,source_file=str(f),sha256=sha(Path(f).read_bytes()),source_ref=src,mode=im.mode,size=list(im.size),color=color,kind=kind,**extra))
vecs=[('dots-1024','dots.svg','#000000','https://commons.wikimedia.org/wiki/File:1000_black_dots.svg','CC BY4.0, Hunsvotti, public authored 1000 dots illustration, not natural scene'),
      ('dots-256','dots.svg','#000000','https://commons.wikimedia.org/wiki/File:1000_black_dots.svg','CC BY4.0, Hunsvotti, second raster size correlated'),
      ('scatter-1728','scatter.svg','#4f81bd','https://commons.wikimedia.org/wiki/File:A_scatter_plot_without_missing_categories.svg','CC0, Smallman12q, published scatter plot')]
for id,source,color,url,license in vecs:
 f=root/'raster'/f'{id}.png'
 if f.exists():case(id,f,color,{'url':url,'license':license,'svg_sha':sha((root/'sources'/source).read_bytes())},'published-render')
for id in ['unifont-0000','unifont-0004']:
 f=root/'sources'/f'{id}.png'
 if f.exists():case(id,f,'#000000',{'url':f'https://unifoundry.com/unifont/png/plane00/uni{id[-4:]}.png','license':'GNU Unifont dual OFL1.1/GPL2+ with font embedding exception; no source redistributed','notice':'https://unifoundry.com/unifont/'},'authored-bitmap-glyph-page')
f=root/'sources'/'vega-labeled.png'
if f.exists():case('vega-labeled',f,'#4c78a7',{'url':'https://vega.github.io/vega/examples/img/labeled-scatter-plot.png','page':'https://vega.github.io/vega/examples/labeled-scatter-plot/','license':'Vega BSD-3-Clause project, published chart thumbnail; no source redistributed'},'published-thumbnail')
z=ZipFile(root/'sources'/'bbbc039-masks.zip');names=sorted(n for n in z.namelist() if n.endswith('.png') and not n.startswith('__MACOSX'))[:8]
for i,n in enumerate(names):
 raw=z.read(n);f=root/'raster'/f'mask-{i}.png';f.write_bytes(raw)
 case(f'mask-{i}',f,'#010000',{'url':'https://bbbc.broadinstitute.org/BBBC039','archive':'https://data.broadinstitute.org/bbbc/BBBC039/masks.zip','archive_sha':sha((root/'sources'/'bbbc039-masks.zip').read_bytes()),'member':n,'license':'CC0, Caicedo et al. 2018; original human-authored segmentation annotation'},'authored-mask')
# near-cap controls. 1M isolated exact-color components (4M pixels),
# one fully connected component, missing selected color, diagonal/touch,
# alpha matte and exact same-palette negative.
v=np.full((2000,2000,3),255,np.uint8);v[::2,::2]=0
for id,a,col in [('fragmented-max',v,'#000000'),('solid-max',np.zeros_like(v),'#000000'),('missing',np.full((64,64,3),255,np.uint8),'#000000')]:
 f=root/'raster'/f'{id}.png';Image.fromarray(a).save(f);case(id,f,col,{'license':'authored synthetic control'},'synthetic')
a=np.full((64,64,4),255,np.uint8);a[::2,::2,:3]=0;a[::2,::2,3]=0;a[1,1,:3]=0;a[1,1,3]=255
f=root/'raster/alpha.png';Image.fromarray(a).save(f);case('alpha',f,'#000000',{'license':'authored synthetic control; transparent black must composite white'},'synthetic')
a=np.full((64,64,3),255,np.uint8);a[0,0]=0;a[1,1]=0;a[4,4]=0;a[4,5]=[0,0,1];a[5,5]=0
f=root/'raster/diagonal.png';Image.fromarray(a).save(f);case('diagonal-near',f,'#000000',{'license':'authored synthetic control; exact vs near and 8-neighbor diagonal'},'synthetic')
Path('freeze.json').write_text(json.dumps({'thresholds':[1,2,4,8,16,32,64,128],'plans':plans},indent=2)+'\n')
print('FREEZE',len(plans),sha(Path('freeze.json').read_bytes()))
