"""New 4K native color-query workflow, source-authored geometry before queries."""
from pathlib import Path
import hashlib,json,math,os
from PIL import Image
from playwright.sync_api import sync_playwright
P=Path(__file__).resolve().parent;ROOT=P.parent;O=P/'rasters';O.mkdir(exist_ok=True);H=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();cases=[]
old=json.loads((ROOT/'roi4k-study/freeze.json').read_text())
for family in ('pure','skeleton'):
 s=next(x for x in old['sources'] if x['id']==family);f=next(x for x in s['captures'] if x['kind']=='retina' and x['mode']=='base');img=ROOT/'roi4k-study/rasters'/f['raster'];assert H(img)==f['sha256']; color={'pure':'#1b98f8','skeleton':'#0074d9'}[family];cases.append(dict(id=family+'_ui',family=family,source=str(img.relative_to(ROOT)),source_sha=f['sha256'],size=f['size'],box=f['crop'],colors=[color,'#ffffff','#010203'],basis='Earlier exact actual authored UI page capture and declared target DOM rect; independent source content, not fresh to the project.',source_ref={'repo':s['repo'],'commit':s['commit'],'license':s['license'],'target':s['target'],'witness':f['witness']}))
# Fresh actual 4K raster capture of two previously frozen, publicly credited chart SVGs.
B=Path(os.environ['CHROME_HEADLESS_PATH']);specs=[('energy-chart',ROOT/'scanline-study/inputs/energy.svg',1000,750,(150,100,950,630),['#dd4444','#6666dd','#22aa22','#010203'],'Actual source plot rect, red/blue/green path stroke values declared in SVG; prior scanline study authored chart source.'),('stacked-chart',ROOT/'palette-study/inputs/stacked.svg',692,395,(0,0,692,395),['#ffffff','#010203'],'Whole published chart source view; discover exact colors via palette then compare source-authored known fills. Prior native palette source.')]
with sync_playwright() as pw:
 for cid,src,w,h,box,colors,basis in specs:
  b=pw.chromium.launch(executable_path=str(B),headless=True,chromium_sandbox=True,args=['--disable-dev-shm-usage','--disable-background-networking']);c=b.new_context(viewport={'width':1920,'height':1080},device_scale_factor=2,java_script_enabled=False,service_workers='block',color_scheme='light');p=c.new_page();url='https://fixture.invalid/source.svg';p.route('**/*',lambda r:r.fulfill(status=200,content_type='image/svg+xml',body=src.read_bytes()) if r.request.url==url else r.abort());p.goto(url,wait_until='load');p.evaluate('document.fonts.ready');o=p.evaluate('''()=>{const e=document.documentElement,r=e.getBoundingClientRect();return {rect:[r.left,r.top,r.right,r.bottom],width:e.width.baseVal.value,height:e.height.baseVal.value,observed:[...e.querySelectorAll('path,rect,polyline,line,polygon')].map(el=>{let s=getComputedStyle(el),r=el.getBoundingClientRect();return {id:el.id||null,fill:s.fill,stroke:s.stroke,opacity:s.opacity,rect:[r.left,r.top,r.right,r.bottom]}})}}''');assert o['width']==w and o['height']==h,o;assert o['rect']==[0,0,w,h],o['rect'];native=[2*x for x in box];
  if cid=='stacked-chart':
   # Literal source computed opaque fill values, independently observed in authored DOM before raster query.
   for q in o['observed']:
    for field in ('fill','stroke'):
     v=q[field]
     if v.startswith('rgb('):
      val='#'+''.join(f'{int(x):02x}' for x in v[4:-1].split(', '));
      if val not in colors and val not in ('#000000',):colors.append(val)
   colors=colors[:6]
  out=O/(cid+'.png');p.screenshot(path=str(out),animations='disabled');cases.append(dict(id=cid,family=cid,source=str(out.relative_to(ROOT)),source_sha=H(out),size=[3840,2160],box=native,colors=colors,basis=basis,authored=o,source_ref={'path':str(src.relative_to(ROOT)),'sha256':H(src)}));b.close()
# Actual independent Bootstrap bordered example from previously frozen 4K table study, chosen target region with declared source colors.
f=json.loads((ROOT/'table-crop-study/frozen-cases.json').read_text());s=next(x for x in f['cases'] if x['id']=='bootstrap-primary');src=ROOT/'table-crop-study/rasters/bootstrap-primary.png';assert H(src)==s['sha256'];cases.append(dict(id='bootstrap-table',family='Bootstrap',source=str(src.relative_to(ROOT)),source_sha=s['sha256'],size=s['dimensions'],box=s['box'],colors=['#0d6efd','#212529','#ffffff','#010203'],basis='Authored primary table border and source text color from CSS; native DOM full table bbox, prior actual table-study source.',source_ref={'url':s['url'],'assets':s['assets'],'oracle':s['oracle']}))
for c in cases:
 with Image.open(ROOT/c['source']) as im:assert im.size==tuple(c['size']) and im.mode=='RGB';
 x,y,X,Y=c['box'];assert 0<=x<X<=c['size'][0] and 0<=y<Y<=c['size'][1];assert (X-x)*(Y-y)<=4_000_000
(P/'frozen-cases.json').write_text(json.dumps({'protocol':'Explicit native color ROI QA on actual source-authored UI/chart rectangles in 4K RGB PNG originals (two previous exact 4K UI, two newly rendered 4K approved public SVG sources already known to project, one previous Bootstrap 4K table). All plans frozen before any library query. Measure existing full and crop cap, direct caller crop/export existing region/palette/batch APIs and raw independent exact histogram/8-neighbor region oracle; local coordinate provenance loss, actual native origin vs exported crop and one decode/ROI workflow. Runs/connectivity full source semantics must stay unchanged, record current refusal and direct ROI recipe limitation (cropped connectivity cannot claim whole source). No blanket caps or API widening; candidate only if strong useful same evidence with bounded source max9M and ROI4M, no unrelated source/alpha/precision/format change. Retain absence/physical semantics and any adverse. Parent exact promoted base required before any runtime recommendation/edits.','cases':cases},indent=2)+'\n')
print(H(P/'frozen-cases.json'));print([(c['id'],c['box'],c['colors']) for c in cases])
