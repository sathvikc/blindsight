"""Freeze source-disjoint actual demo 4K and control viewports before measurement."""
from playwright.sync_api import sync_playwright
from pathlib import Path
from urllib.parse import urlparse
import hashlib,json,math
P=Path(__file__).resolve().parent;I=P/'inputs';O=P/'rasters';O.mkdir(exist_ok=True)
sha=lambda x:hashlib.sha256(x.read_bytes()).hexdigest()
browser=P.parent/'literal-text-study/chrome-headless-shell-linux64/chrome-headless-shell'
sources=[
 dict(id='pure',repo='pure-css/pure-css.github.io',commit='7f4a9f03a0225b44507cf751c6790cb990ea0262',html='/layouts/email/index.html',files={'/layouts/email/index.html':'pure-email.html','/css/pure/pure-min.css':'pure.min.css','/layouts/email/styles.css':'pure-email.css'},target='.primary-button.pure-button',text='ComposE',license='Yahoo BSD (actual published site code and CSS notice); external avatar images blocked'),
 dict(id='skeleton',repo='skeleton-framework/skeleton-framework',commit='97282ee59e8d6da95f9fc84f9b71ec131108fd53',html='/dist/index.html',files={'/dist/index.html':'skeleton.html','/dist/skeleton.css':'skeleton.css'},target='.demo-col',text='Twelve columns',license='MIT; LICENSE-skeleton.txt'),
 dict(id='apg',repo='w3c/aria-practices',commit='cd214bd34a458293874367971d546c7c08c0e5d7',html='/content/patterns/grid/examples/data-grids.html',files={'/content/patterns/grid/examples/data-grids.html':'apg-grid.html','/content/shared/css/core.css':'apg-core.css','/content/patterns/grid/examples/css/menuButton.css':'apg-menu.css','/content/patterns/grid/examples/css/dataGrids.css':'apg-grid.css','https://www.w3.org/StyleSheets/TR/2016/base.css':'apg-w3c-base.css'},target='#ex1-grid td:nth-child(2)',text='DEPOSIT',license='W3C Software and Document License; LICENSE-apg.md')]
# Actual desktop Retina 1920 CSS viewport at 2x and native control 1920x1080.
out=[]
with sync_playwright() as pw:
 for s in sources:
  source_hashes={f:sha(I/f) for f in s['files'].values()};rows=[]
  for kind,scale in [('retina',2),('ordinary',1)]:
   for mode in ('base','repeat','text','line'):
    b=pw.chromium.launch(executable_path=str(browser),headless=True,chromium_sandbox=True,args=['--disable-dev-shm-usage','--disable-background-networking'])
    c=b.new_context(viewport={'width':1920,'height':1080},device_scale_factor=scale,java_script_enabled=False,service_workers='block',locale='en-US',reduced_motion='reduce',color_scheme='light')
    assets={('https://fixture.invalid'+k if k.startswith('/') else k):I/f for k,f in s['files'].items()};served=set()
    def route(r):
     u=r.request.url;f=assets.get(u)
     if f is None:r.abort();return
     served.add(f.name);r.fulfill(status=200,content_type='text/css' if f.suffix=='.css' else 'text/html',body=f.read_bytes())
    c.route('**/*',route);page=c.new_page();page.goto('https://fixture.invalid'+s['html'],wait_until='load');page.evaluate('document.fonts.ready')
    page.evaluate("()=>{const s=document.createElement('style');s.textContent='*, *::before, *::after { transition: none !important; animation: none !important; }';document.head.appendChild(s)}")
    target=page.locator(s['target']).first;assert target.count()==1
    target.evaluate('(e)=>e.scrollIntoView({block:"center",behavior:"instant"})')
    if mode=='text':target.evaluate('(e,t)=>{e.textContent=t}',s['text'])
    if mode=='line':target.evaluate('(e)=>{e.style.setProperty("box-shadow","inset 0 1px 0 #d83933","important")}')
    witness=target.evaluate('(e)=>{let r=e.getBoundingClientRect(),s=getComputedStyle(e);return {box:[r.left,r.top,r.right,r.bottom],text:e.textContent,background:s.backgroundColor,shadow:s.boxShadow,scroll:[scrollX,scrollY]}}')
    box=[math.floor(witness['box'][0]*scale),math.floor(witness['box'][1]*scale),math.ceil(witness['box'][2]*scale),math.ceil(witness['box'][3]*scale)]
    assert 0<=box[0]<box[2]<=1920*scale and 0<=box[1]<box[3]<=1080*scale,(s['id'],mode,box)
    f=O/f"{s['id']}-{kind}-{mode}.png";page.screenshot(path=str(f),animations='disabled',caret='hide')
    rows.append({'kind':kind,'mode':mode,'size':[1920*scale,1080*scale],'pixel_box':box,'witness':witness,'raster':f.name,'sha256':sha(f),'bytes':f.stat().st_size,'served':sorted(served),'browser':b.version});b.close();print(s['id'],kind,mode,box,flush=True)
  # Freeze union target ROI, with 8 native pixel margin at each view edge.
  for kind in ('retina','ordinary'):
   a=[r for r in rows if r['kind']==kind];w,h=a[0]['size'];boxes=[r['pixel_box'] for r in a]
   crop=[max(0,min(x[0] for x in boxes)-8),max(0,min(x[1] for x in boxes)-8),min(w,max(x[2] for x in boxes)+8),min(h,max(x[3] for x in boxes)+8)]
   for row in a:row['crop']=crop
  out.append({**s,'source_sha256':source_hashes,'captures':rows})
manifest={'protocol':'Three original public layout/ARIA examples, locally rendered fixed 1920x1080 CSS viewport at 1x and 2x, independent fresh browser processes, external resources blocked and pinned permitted CSS only; no personal data/images fetched. Stored native 3840x2160 Retina images, exact same-view coordinate asserted by caller. Fixed DOM text/accent edits, repeated no-edit; ROI union actual authored DOM boxes + eight native pixel margin. No comparisons between 1x and 2x. Freeze before scoring. Compare actual existing native refusal, explicit known crop exported losslessly, direct signed sample+independent CCL, inspect_region ordinary recipe, full-source decode + sequential crop variant with strict source validation. Whole-original 4M native caps intentionally unchanged during research. Report actual bounded source/ROI and no partial-decode claim.','sources':out}
(P/'freeze.json').write_text(json.dumps(manifest,indent=2)+'\n');print('freeze',sha(P/'freeze.json'))
