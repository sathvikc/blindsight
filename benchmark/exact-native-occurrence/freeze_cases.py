from pathlib import Path
from collections import defaultdict
import math,json,hashlib,struct,zlib
import numpy as np
from PIL import Image
P=Path('inputs');P.mkdir(exist_ok=True);sha=lambda b:hashlib.sha256(b).hexdigest();cases=[];cap=json.loads(Path('capture-freeze.json').read_text());manual=json.loads(Path('manual-authored-freeze.json').read_text());orig=json.loads(Path('source-original-hash-witness.json').read_text());assert sha(Path('protocol.md').read_bytes())==orig['protocol_sha256'];assert all(sha((Path('sources')/p).read_bytes())==v for p,v in orig['source_hashes'].items())

def bbox(x):return [math.floor(x[0]),math.floor(x[1]),math.ceil(x[2]),math.ceil(x[3])]
def case(id,family,source,query_box,authored,kind,scope='admitted',note=''):
 im=Image.open(source).convert('RGB');q=im.crop(query_box);path=P/(id+'-query.png');q.save(path);size=im.size;assert 0<=query_box[0]<query_box[2]<=size[0] and 0<=query_box[1]<query_box[3]<=size[1];cases.append({'id':id,'family':family,'reference':str(source),'reference_sha256':sha(Path(source).read_bytes()),'reference_size':list(size),'query':str(path),'query_sha256':sha(path.read_bytes()),'query_size':list(q.size),'query_box':query_box,'authored_boxes':authored,'kind':kind,'scope':scope,'note':note})

for c in cap['captures']:
 if c['family']=='scatter':
  bs=[bbox(x['box'])for x in c['authored']];box=bs[8];case('scatter-diamond','scatter',c['path'],box,bs,'actual_marker',note='Native rendered SVG marker; authored boxes from vector DOM, equality not assumed.');case('scatter-tiny-center','scatter',c['path'],[math.floor((box[0]+box[2])/2)-2,math.floor((box[1]+box[3])/2)-2,math.floor((box[0]+box[2])/2)+3,math.floor((box[1]+box[3])/2)+3],[],'actual_tiny',note='Tiny interior fragment, not a marker count.');continue
 groups=defaultdict(list)
 for x in c['authored']:
  b=bbox(x['box']);k=(x['kind'] if x['class']=='form-icon' or c['family']=='uikit' else x['class'],x['checked'],x['disabled'],b[2]-b[0],b[3]-b[1]);groups[k].append(b)
 # All visibly repeated authored groups, then at most two single groups in source order.
 wanted=[(k,v)for k,v in groups.items()if len(v)>1]+[(k,v)for k,v in groups.items()if len(v)==1][:2]
 for i,(k,v) in enumerate(wanted):case(c['id']+'-group-'+str(i),c['family'],c['path'],v[0],v,'actual_ui_repeated' if len(v)>1 else 'actual_ui_single',note=str(k))
 if c['id']=='spectre-2':
  x=next(a for a in c['authored']if 'icon-check' in a['class']);b=bbox(x['box']);case('spectre-tiny-check','spectre',c['path'],[b[0]+4,b[1]+4,b[0]+10,b[1]+10],[],'actual_tiny',note='Caller-known tiny check mark portion, no whole-icon identity claim.')

for x in manual['gnometris']:case(x['id'],'gnometris','sources/gnometris.png',x['query'],x['authored'],'actual_game' if 'tiny' not in x['id'] and 'flat' not in x['id'] else 'actual_tiny_or_flat',note=x['intent'])
# Original KMines published PNG has nonopaque samples. Strict native exact must refuse.
# Separately create explicit caller-chosen white matte; this is not raw sample equality.
raw=Image.open('sources/kmines.png');assert raw.getchannel('A').getextrema()==(0,255);matte=Image.new('RGB',raw.size,'white');matte.paste(raw,mask=raw.getchannel('A'));matte.save(P/'kmines-explicit-white.png')
for x in manual['kmines']:
 def box(rc):
  r,c=rc;l=x['grid_anchor'][0]+c*x['pitch'];t=x['grid_anchor'][1]+r*x['pitch'];return [l,t,l+x['size'][0],t+x['size'][1]]
 q=box(x['query_rc']);a=[box(v)for v in x['authored_rc']]
 case(x['id'],'kmines','sources/kmines.png',q,a,'actual_alpha_refusal','nonopaque_image',note=x['intent']+' Original nonopaque, strict native refuses.')
 case(x['id']+'-white-matte','kmines',P/'kmines-explicit-white.png',q,a,'explicit_rendered_derivative',note='Explicit caller-chosen white matte, not raw source; supplementary.')

# Controlled fixtures, deterministic source bytes, no matching yet.
def save(name,a,mode=None):p=P/(name+'.png');Image.fromarray(a,mode=mode).save(p);return p
def pair(id,q,r,kind,scope='admitted',note=''):
 qi=Image.open(q);ri=Image.open(r);cases.append({'id':id,'family':'synthetic','query':str(q),'query_sha256':sha(Path(q).read_bytes()),'query_size':list(qi.size),'reference':str(r),'reference_sha256':sha(Path(r).read_bytes()),'reference_size':list(ri.size),'query_box':None,'authored_boxes':[],'kind':kind,'scope':scope,'note':note})
rng=np.random.default_rng(721)
q=np.array([[[17,34,51]]],np.uint8);r=np.zeros((24,32,3),np.uint8);r[2,5]=q[0,0];r[6,14]=q[0,0];pair('tiny-one',save('tiny-one-q',q),save('tiny-one-r',r),'synthetic_tiny',note='Two exact 1×1 positions, no identity.')
q=np.full((6,6,3),123,np.uint8);r=np.full((100,100,3),123,np.uint8);pair('flat-overlap',save('flat-q',q),save('flat-r',r),'synthetic_cap',note='All 95×95 offsets exact, overlapping not objects.')
q=np.zeros((8,8,3),np.uint8);q[:,::2]=255;r=np.zeros((80,100,3),np.uint8);r[:,::2]=255;pair('periodic-overlap',save('periodic-q',q),save('periodic-r',r),'synthetic_cap',note='Periodic overlapping windows.')
q=rng.integers(0,256,size=(12,12,3),dtype=np.uint8);r=rng.integers(0,256,size=(80,100,3),dtype=np.uint8)
for x,y in ((10,10),(60,10),(30,50)):r[y:y+12,x:x+12]=q
r[51,31,0]=int(r[51,31,0])^1;pair('near-one-channel',save('near-q',q),save('near-r',r),'synthetic_near',note='Two exact placed patches plus one channel-bit changed copy.')
q=np.zeros((12,12,3),np.uint8);q[:,::2]=255;q[4,4,0]=254;r=np.zeros((256,256,3),np.uint8);r[:,::2]=255;pair('work-cap-negative',save('work-q',q),save('work-r',r),'synthetic_cap',note='Common anchor rows, every complete patch differs at least one pixel, no false absent if bounded work prevents completion.')
q=rng.integers(0,256,size=(9,9,3),dtype=np.uint8);r=rng.integers(0,256,size=(19,23,3),dtype=np.uint8);pair('absent',save('absent-q',q),save('absent-r',r),'synthetic_absent');pair('larger-than-source',P/'absent-r.png',P/'absent-q.png','synthetic_absent')
# Native policy controls: actual encoded precision/opacity/frame/format/geometry.
base=np.full((20,20,3),[17,34,51],np.uint8);b=save('policy-opaque',base);q=save('policy-q',base[:8,:8]);rgba=np.dstack((base,np.full((20,20),255,np.uint8)));opaque=save('policy-rgba',rgba);rgba[0,0,3]=0;key=save('policy-nonopaque',rgba);pair('opaque-rgba',q,opaque,'synthetic_policy');pair('nonopaque-outside',q,key,'synthetic_policy','nonopaque_image')
# Gray16 and RGB16 with hand-encoded IHDR, exact original high-depth samples.
gray=save('policy-gray16',np.full((20,20),32768,np.uint16));pair('gray16-source',q,gray,'synthetic_policy','unsupported_sample_depth')
def chunk(t,d):return struct.pack('!I',len(d))+t+d+struct.pack('!I',zlib.crc32(t+d)&0xffffffff)
header=chunk(b'IHDR',struct.pack('!2I5B',20,20,16,2,0,0,0));data=zlib.compress((b'\0'+(b'\x12\x34\x56\x78\x9a\xbc'*20))*20);p=P/'policy-rgb16.png';p.write_bytes(b'\x89PNG\r\n\x1a\n'+header+chunk(b'IDAT',data)+chunk(b'IEND',b''));pair('rgb16-source',q,p,'synthetic_policy','unsupported_sample_depth')
im=Image.fromarray(base);gif=P/'policy-animation.gif';im.save(gif,save_all=True,append_images=[Image.new('RGB',im.size,'white')],duration=100);pair('animated',q,gif,'synthetic_policy','animated_image')
tif=P/'policy.tiff';im.save(tif);pair('tiff',q,tif,'synthetic_policy','unsupported_format')
cm=P/'policy-cmyk.jpg';im.convert('CMYK').save(cm);pair('cmyk',q,cm,'synthetic_policy','unsupported_mode')
# JPEG EXIF orientation metadata is not applied in native encoded coordinates.
a=rng.integers(0,256,size=(32,48,3),dtype=np.uint8);exif=Image.Exif();exif[274]=6;jpg=P/'policy-orientation.jpg';Image.fromarray(a).save(jpg,quality=95,exif=exif);case('jpeg-native-orientation','synthetic',jpg,[5,7,15,17],[[5,7,15,17]],'synthetic_policy',note='Decoded native sample crop; orientation tag not applied.')
large=P/'policy-over.png';Image.new('RGB',(4097,16)).save(large);pair('side-cap',q,large,'synthetic_policy','input_cap')
large=P/'policy-area.png';Image.new('RGB',(4096,1954)).save(large);pair('area-cap',q,large,'synthetic_policy','input_cap')
large=P/'policy-large-query.png';Image.new('RGB',(257,3)).save(large);pair('query-cap',large,b,'synthetic_policy','input_cap')
# 32MiB source byte cap: actual legitimate PNG padded trailing bytes, no decoder needed for resource refusal.
p=P/'policy-byte-cap.png';p.write_bytes(b.read_bytes());with_file=p.open('ab');with_file.truncate(32*1024*1024+1);with_file.close();pair('byte-cap',q,p,'synthetic_policy','source_bytes_cap')
Path('corpus-freeze.json').write_text(json.dumps({'protocol_sha256':sha(Path('protocol.md').read_bytes()),'capture_sha256':sha(Path('capture-freeze.json').read_bytes()),'manual_sha256':sha(Path('manual-authored-freeze.json').read_bytes()),'cases':cases},indent=2)+'\n');print(len(cases),'frozen plans:',[(c['id'],c['scope'],c['query_size'],len(c['authored_boxes']))for c in cases])
