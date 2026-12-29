"""Frozen offline render cases, public MIT source code; no measurement here."""
import hashlib,json,subprocess,re
from pathlib import Path
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright
P=Path(__file__).resolve().parent;root=P.parent;I=P/'inputs';O=P/'rasters';O.mkdir(exist_ok=True)
browser=root/'literal-text-study/chrome-headless-shell-linux64/chrome-headless-shell'
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
cases=[
 dict(id='simple',repo='kevquirk/simple.css',commit='3f33398dda1e724ec7a8edd2cb529c01a544e94c',html='index.html',css=['simple.css'],license='LICENSE',target='#input__text'),
 dict(id='water',repo='kognise/water.css',commit='d950cbc9f8607521587fae1aa523f85e25f8396f',html='docs/index.html',css=['docs/style.css'],license='LICENSE.md',target='#id',pinned_css='https://cdn.jsdelivr.net/npm/water.css@2.1.1/out/light.min.css'),
 dict(id='sakura',repo='oxalorg/sakura',commit='1eab9fd871abc74ec74d1a6f18ee56148f5a4b8f',html='test.html',css=['css/normalize.css','css/sakura.css'],license='LICENSE.txt',target='#input__text')]
# Each controlled modification is decided before comparing pixels.
modes=['base','repeat','lcd-disabled','text-edit','accent-line','subtle-line','strong-fill']
out=[]
with sync_playwright() as pw:
 for spec in cases:
  name=spec['id'];d=I/name
  assert subprocess.check_output(['git','-C',str(d),'rev-parse','HEAD'],text=True).strip()==spec['commit']
  source={x:sha(d/x) for x in [spec['html'],*spec['css'],spec['license']]}
  if name=='water':source['water-light.min.css']=sha(I/'water-light.min.css')
  rows=[]
  for mode in modes:
   # Separate independent browser processes for repeat and variation controls.
   args=['--disable-dev-shm-usage','--disable-background-networking']
   if mode=='lcd-disabled':args.append('--disable-lcd-text')
   b=pw.chromium.launch(executable_path=str(browser),headless=True,chromium_sandbox=True,args=args)
   c=b.new_context(viewport={'width':1000,'height':800},device_scale_factor=1,java_script_enabled=False,service_workers='block',locale='en-US',reduced_motion='reduce',color_scheme='light')
   url='https://fixture.invalid/'+spec['html'];assets={'/'+x:d/x for x in spec['css']};assets['/'+spec['html']]=d/spec['html']
   if name=='water':assets['/docs/water.css/water.min.css']=I/'water-light.min.css'
   served=set()
   def route(r):
    p=urlparse(r.request.url)
    if p.netloc!='fixture.invalid' or p.path not in assets:r.abort();return
    f=assets[p.path];served.add(p.path);r.fulfill(status=200,content_type='text/css' if f.suffix=='.css' else 'text/html',body=f.read_bytes())
   c.route('**/*',route);page=c.new_page();page.goto(url,wait_until='load');page.evaluate('document.fonts.ready')
   e=page.locator(spec['target']);assert e.count()==1
   page.evaluate("()=>{const s=document.createElement('style');s.textContent='*, *::before, *::after { transition: none !important; animation: none !important; }';document.head.appendChild(s)}")
   e.evaluate('(e)=>{e.scrollIntoView({block:"center",behavior:"instant"});e.value="Project A";e.blur()}')
   if mode=='text-edit':e.evaluate('(e)=>{e.value="Project B"}')
   if mode=='accent-line':e.evaluate('(e)=>{e.style.setProperty("box-shadow","inset 0 1px 0 #d83933","important")}')
   if mode=='subtle-line':e.evaluate('(e)=>{let s=getComputedStyle(e),v=s.backgroundColor.match(/\\d+/g).slice(0,3).map(Number);let c=v.map(x=>x>253?x-2:x+2);e.style.setProperty("box-shadow","inset 0 1px 0 rgb("+c.join(",")+")","important")}')
   if mode=='strong-fill':e.evaluate('(e)=>{e.style.setProperty("background-color","#e2a1ca","important")}')
   target=e.evaluate('(e)=>{let r=e.getBoundingClientRect(),s=getComputedStyle(e);return {box:[Math.floor(r.left),Math.floor(r.top),Math.ceil(r.right),Math.ceil(r.bottom)],text:e.value,scroll:[scrollX,scrollY],background:s.backgroundColor,color:s.color,shadow:s.boxShadow,border:s.border,font:s.font}}')
   assert 0<=target['box'][0]<target['box'][2]<=1000 and 0<=target['box'][1]<target['box'][3]<=800,(name,mode,target)
   f=O/f'{name}-{mode}.png';page.screenshot(path=str(f),animations='disabled',caret='hide')
   rows.append({'mode':mode,'raster':f.name,'sha256':sha(f),'target':target,'served':sorted(served),'browser':b.version})
   b.close();print(name,mode,flush=True)
  out.append({**spec,'source_sha256':source,'captures':rows})
manifest={'protocol':'Separate offline 1000x800 native Chromium captures; transitions and animations disabled before recording computed style, initial capture freeze retained because styles in Water.css transition at the instant of mutation; caller known same viewport, CSS source and selected DOM box. Source demos are fixed public MIT code; Simple and Sakura share HTML5 test-page lineage but CSS distinct. All external resources aborted; no live-site change claim. Base text assigned locally, identical independent browser repeat and LCD-disabled variation, one-character change, one-pixel conspicuous and subtle change, strong fill. Clean edit oracle is native decoded difference of uncompressed base and edited view, not a semantic or glyph mask. Before measuring, preselect thresholds [0,1,2,4,8,16,32,64], encode both clean and edited views as JPEG q95/q80 and WebP q90/q70, mixed encode baseline PNG vs edited codec and same-codec baseline vs edited. No automatic tolerance, no threshold tuning. Record exact counts, clean edit retained vs missed and non-oracle differences. Direct NumPy+ImageMagick mask and SciPy geometry independently. Existing exact and salient results distinct contracts.', 'sources':out,'thresholds':[0,1,2,4,8,16,32,64],'codec_modes':[dict(type='JPEG',quality=95,subsampling=0),dict(type='JPEG',quality=80,subsampling=2),dict(type='WEBP',quality=90),dict(type='WEBP',quality=70)]}
(P/'freeze.json').write_text(json.dumps(manifest,indent=2)+'\n');print('freeze',sha(P/'freeze.json'))
