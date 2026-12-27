"""Create and freeze controlled inputs. No matching or BlindSight candidate code."""
from pathlib import Path
import hashlib,json,shutil,subprocess,sys
from PIL import Image,ImageDraw
src,out=map(Path,sys.argv[1:]);out.mkdir(exist_ok=True)
here=Path(__file__).resolve().parent;fixtures=here.parents[1]/'tests/fixtures/avif'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def cmd(*args):return subprocess.check_output(args,stderr=subprocess.PIPE)
starbase='https://raw.githubusercontent.com/link-u/avif-sample-images/c666a368b73006246694919b5dbcc078317af6cc/'
sources=[]
for name,url,rights,kind in [
 ('star-8bpc.avifs',starbase+'star-8bpc.avifs','Ryo Hirafuji; CC BY 4.0; https://github.com/link-u/avif-sample-images/blob/c666a368b73006246694919b5dbcc078317af6cc/README.md','published'),
 ('star-8bpc-with-alpha.avifs',starbase+'star-8bpc-with-alpha.avifs','Ryo Hirafuji; CC BY 4.0; same pinned README','limited-alpha'),
 ('star-12bpc-with-alpha.avifs',starbase+'star-12bpc-with-alpha.avifs','Ryo Hirafuji; CC BY 4.0; same pinned README','limited-alpha'),
 ('sample.avif','https://samplefiles-cdn.com/image/avif/sample-animated-480x270.avif','CC0; https://samplefiles.com/image/avif/','published'),
 ('cloth.gif','https://upload.wikimedia.org/wikipedia/commons/f/f3/Rigid_soft_cloth_physics.gif','Drummyfish; CC0; https://commons.wikimedia.org/wiki/File:Rigid_soft_cloth_physics.gif','source-derivative'),
 ('water.gif','https://upload.wikimedia.org/wikipedia/commons/3/31/Water_molecule_simple_gif_animation.gif','Ingvald Straume; CC0; https://commons.wikimedia.org/wiki/File:Water_molecule_simple_gif_animation.gif','source-derivative')]:
 p=src/name;assert p.is_file() and p.stat().st_size>0
 sources.append(dict(name=name,url=url,rights=rights,kind=kind,bytes=p.stat().st_size,sha256=sha(p)))
 if name.endswith('.avifs') or name.endswith('.avif'):shutil.copyfile(p,out/name)
for name,fmt in [('cloth','yuv444p'),('water','yuv420p')]:
 subprocess.run(['ffmpeg','-v','error','-y','-i',str(src/(name+'.gif')),'-frames:v','12','-an','-vf','format='+fmt,'-c:v','libaom-av1','-crf','18','-cpu-used','6','-threads','1','-fps_mode','passthrough',str(out/(name+'.avif'))],check=True)
for f in fixtures.glob('*.avif'):shutil.copyfile(f,out/f.name)
frames=[]
for i in range(4):
 im=Image.new('RGBA',(64,48),(0,0,0,0));d=ImageDraw.Draw(im)
 d.rectangle((4+i*7,5,31+i*7,32),fill=(18+55*i,210-30*i,72+40*i,64+i*48));d.rectangle((2,35,61,44),fill=(35*i,255-40*i,20,255));frames.append(im)
frames[0].save(out/'variable-alpha.avif',save_all=True,append_images=frames[1:],duration=[41,83,127,249],quality=100,subsampling='4:4:4',max_threads=1)
# Pillow's sequence encoder crashed (SIGSEGV) with EXIF orientation 6 in both RGB and RGBA preparation attempts. Use a documented FFmpeg track matrix instead; this is a native-pixel, not display, control.
subprocess.run(['ffmpeg','-v','error','-y','-noautorotate','-display_rotation','90','-i',str(src/'cloth.gif'),'-frames:v','4','-an','-vf','format=yuv444p','-c:v','libaom-av1','-crf','18','-cpu-used','6','-threads','1',str(out/'rotation-track.avif')],check=True)
# A selected packet's AV1 bytes are invalidated, leaving container boundaries unchanged.
p=out/'star-8bpc.avifs';v=bytearray(p.read_bytes())
pkts=json.loads(cmd('ffprobe','-v','error','-select_streams','1','-show_packets','-show_entries','packet=pos,size','-of','json',str(p)))['packets']
pos,size=int(pkts[3]['pos']),int(pkts[3]['size']);v[pos:pos+size]=b'\xff'*size
(out/'corrupt-selected.avif').write_bytes(v);(out/'truncated.avif').write_bytes(p.read_bytes()[:64])
# Size caps: source >16MiB without expanding decoder work; actual pixel cap at index 31 on a small compressed large-frame sequence.
with (out/'too-many-bytes.avif').open('wb') as f:f.write(p.read_bytes());f.truncate(16*1024*1024+1)
large=Image.new('RGB',(1100,1000),'navy');extra=Image.new('RGB',large.size,'yellow')
# Two frames are sufficient: selected index31 is over work cap before seek.
large.save(out/'work-cap.avif',save_all=True,append_images=[extra],duration=[200,300],quality=50,max_threads=1)
rows=[]
for f in sorted(out.glob('*.avif*')):
 rows.append(dict(file=f.name,bytes=f.stat().st_size,sha256=sha(f)))
(out/'input-manifest.json').write_text(json.dumps(dict(sources=sources,files=rows,corruption={'source':'star-8bpc.avifs','stream':1,'frame':3,'packet_position':pos,'packet_size':size}),indent=2)+'\n')
print('input manifest',sha(out/'input-manifest.json'))
