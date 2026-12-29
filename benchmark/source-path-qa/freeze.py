"""Render fixed-layout source edge omission references and explicit visibility controls."""
import copy,hashlib,json,re,subprocess,xml.etree.ElementTree as ET
from pathlib import Path
from PIL import Image
import numpy as np

S='http://www.w3.org/2000/svg';ET.register_namespace('',S);ET.register_namespace('xlink','http://www.w3.org/1999/xlink')
source=Path('../graph-workflow/bazel.svg');sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();assert sha(source)=='5891b54821dd4e2c873c90358065840054491e16ee068f2e7e39b4b578abb857'
root=ET.parse(source).getroot();g=root.find(f'{{{S}}}g');assert g.attrib['transform']=='scale(1 1) rotate(0) translate(4 400)'
selected=['edge1','edge6','edge9'];labels={c.attrib['id']:c.find(f'{{{S}}}title').text for c in g.findall(f'{{{S}}}g') if c.attrib.get('id') in selected};assert len(labels)==3

def render(tree,id,width):
 path=f'{id}.svg';ET.ElementTree(tree).write(path,encoding='utf-8',xml_declaration=True);subprocess.run(['inkscape',path,'-w',str(width),'-b','white','-y','1','-o',f'{id}.png'],capture_output=True,check=True)

def variant(edge,only):
 tree=copy.deepcopy(root);group=tree.find(f'{{{S}}}g')
 for c in list(group):
  if c.tag==f'{{{S}}}g' and ((only and c.attrib.get('id')!=edge) or (not only and c.attrib.get('id')==edge)):group.remove(c)
 return tree

def rgb(p):
 with Image.open(p) as im:return np.asarray(im.convert('RGB')).copy()

# Midpoint of the first actual SVG cubic path, fixed before outcome measurement.
edge1=next(c for c in g if c.attrib.get('id')=='edge1');path=edge1.find(f'{{{S}}}path').attrib['d'];values=list(map(float,re.findall(r'-?\d+(?:\.\d+)?',path)));assert len(values)==8 and path.startswith('M') and 'C' in path
points=np.array(values).reshape(4,2);mid=(points[0]+3*points[1]+3*points[2]+points[3])/8;occlusion=[float(mid[0]-4),float(mid[1]-4),8,8]
variants=[]
for width in (1344,672):
 full=f'full-{width}';render(root,full,width)
 assert np.array_equal(rgb(full+'.png'),rgb(f'../graph-workflow/vector-{width}.png'))
 variants.append(full)
 for e in selected if width==1344 else ['edge1']:
  for only,kind in ((False,'without'),(True,'only')):
   id=f'{kind}-{e}-{width}';render(variant(e,only),id,width);variants.append(id)
# Controlled single path occlusion and separate unrelated ink control.
cut=copy.deepcopy(root);group=cut.find(f'{{{S}}}g');ET.SubElement(group,f'{{{S}}}rect',dict(zip(('x','y','width','height'),map(str,occlusion)),fill='white',stroke='none'));render(cut,'occluded-edge1-1344',1344);variants.append('occluded-edge1-1344')
with Image.open('full-1344.png') as im:Image.new('RGB',im.size,'white').save('blank-1344.png')
variants.append('blank-1344');original=Path('../graph-workflow/bazel.png');Path('published-672.png').write_bytes(original.read_bytes());assert sha('published-672.png')=='4d50570f16cac21e7d3a85139fb9b1b7759526e2af412df7e95a17aadd7a4556';variants.append('published-672')
other=Path('../ui-contrast/govuk-default.png');other_expected=next(x for x in json.load(open('../ui-contrast/freeze.json'))['targets'] if x['id']=='govuk-default')['visible_sha'];assert sha(other)==other_expected;Path('unrelated.png').write_bytes(other.read_bytes());variants.append('unrelated')
def describe(id):
 p=id+'.png'
 with Image.open(p) as im:size=list(im.size)
 return dict(id=id,path=p,sha256=sha(p),size=size)
freeze={'protocol':'Source-aware QA only. Three fixed known vector edges (diagonal, long curve, vertical). Use source renderer same fixed-layout full SVG, target-edge-only and target-edge-removed reference. Unambiguous expected ink = pixels where full differs from removed, removed is exact white, and full exactly equals target-only render. No threshold or inferred graph. In known matching native raster, partition unambiguous pixels into exact preserved, exact deletion-like, other. Controls: intact, full removal of edge6, 8x8 source-unit white occlusion at exact cubic midpoint of edge1, blank equal-size, unrelated different-size, and original published different renderer at width672. No same-content/identity inference from blank or renderer mismatch. Actual BlindSight exact-coordinate total diff plus independent direct NumPy/SciPy mask/components; no new API. Freeze all sources/variants before measurements.', 'source_sha256':sha(source),'selected_edges':labels,'occlusion_edge':'edge1','occlusion_rect_source':occlusion,'fixed_widths':[1344,672],'files':[describe(i) for i in variants]}
Path('freeze.json').write_text(json.dumps(freeze,indent=2)+'\n');print('freeze',sha('freeze.json'));print(occlusion)
