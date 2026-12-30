from pathlib import Path
import hashlib,json,math,os
from playwright.sync_api import sync_playwright
import fitz
P=Path(__file__).resolve().parent; I=P/'inputs'; O=P/'rasters'; O.mkdir(exist_ok=True); sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest(); B=Path(os.environ["CHROME_HEADLESS_PATH"])
BS='https://getbootstrap.com/docs/5.3/content/tables/'; DT='https://datatables.net/examples/styling/cell-border.html'; CSS='https://datatables.net/media/css/site-examples.css?_=57381ab1d62a1b8e1364c557e1d01938'
from PIL import Image
J="""e=>{let r=e.getBoundingClientRect(); const rows=[...e.rows].filter(x=>x.closest('table')===e&&x.getBoundingClientRect().height>0); return {rect:[r.left,r.top,r.right,r.bottom],rows:rows.length,cols:Math.max(...rows.map(x=>x.cells.length)),grid:rows.map(x=>[...x.cells].map(c=>{let b=c.getBoundingClientRect(),s=getComputedStyle(c);return{rect:[b.left,b.top,b.right,b.bottom],rowspan:c.rowSpan,colspan:c.colSpan,borders:['Top','Right','Bottom','Left'].map(k=>[s['border'+k+'Width'],s['border'+k+'Style'],s['border'+k+'Color']])}}))}}"""
plans=[('bootstrap-standard','Bootstrap',BS,'table.table-bordered',0,2),('bootstrap-primary','Bootstrap',BS,'table.table-bordered.border-primary',0,2),('bootstrap-primary-6k','Bootstrap',BS,'table.table-bordered.border-primary',0,3),('datatables-cell-border','DataTables',DT,'#example',0,2),('datatables-cell-border-6k','DataTables',DT,'#example',0,3)]
assets={BS:'bootstrap.html','https://getbootstrap.com/docs/5.3/dist/css/bootstrap.min.css':'bootstrap.min.css','https://getbootstrap.com/docs/5.3/assets/_slug_.ZhhCqGDD.css':'bootstrap-site.css',DT:'datatables.html',CSS:'datatables-site.css'}
results=[]
with sync_playwright() as pw:
 for cid,family,url,sel,n,dpr in plans:
  b=pw.chromium.launch(executable_path=str(B),headless=True,chromium_sandbox=True,args=['--disable-dev-shm-usage','--disable-background-networking']); c=b.new_context(viewport={'width':1920,'height':1080},device_scale_factor=dpr,locale='en-US',color_scheme='light',java_script_enabled=(family=='DataTables'),service_workers='block',reduced_motion='reduce')
  served=set()
  def route(r):
   a=assets.get(r.request.url)
   if a is None:r.abort();return
   f=I/a;served.add(a);r.fulfill(status=200,content_type='text/css' if f.suffix=='.css' else 'text/html',body=f.read_bytes())
  c.route('**/*',route); p=c.new_page();p.goto(url,wait_until='load'); p.evaluate('document.fonts.ready')
  if family=='DataTables':
   p.add_style_tag(path=str(I/'datatables.css'));p.add_script_tag(path=str(I/'datatables.js'));p.evaluate("new DataTable('#example')");served.update(['datatables.css','datatables.js'])
  loc=p.locator(sel).nth(n); assert loc.count()==1,(cid,loc.count());loc.evaluate('(e)=>e.scrollIntoView({block:"center",behavior:"instant"})');p.evaluate('document.fonts.ready');oracle=loc.evaluate(J);rect=oracle['rect']; W,H=1920*dpr,1080*dpr; valid=rect[0]>=0 and rect[1]>=0 and rect[2]<=1920 and rect[3]<=1080
  out=O/(cid+'.png');p.screenshot(path=str(out),animations='disabled'); results.append(dict(id=cid,family=family,url=url,selector=sel,index=n,dpr=dpr,dimensions=[W,H],scroll=p.evaluate('[scrollX,scrollY]'),oracle=oracle,box=[round(x*dpr) for x in rect],complete=valid,sha256=sha(out),assets={a:sha(I/a) for a in sorted(served)},visible_other_tables=p.locator('table').evaluate_all('(arr)=>arr.map(e=>{let r=e.getBoundingClientRect();return {rect:[r.left,r.top,r.right,r.bottom],class:e.className}}).filter(x=>x.rect[2]>0&&x.rect[3]>0&&x.rect[0]<1920&&x.rect[1]<1080)')));print(cid,valid,oracle['rows'],oracle['cols'],rect,flush=True);b.close()
# CMS embedded monochrome raster actual source control; compound grid with merged title/footnotes, not a rectangular qualified target.
doc=fitz.open(I/'cms1502fc.pdf');page=doc[7];r=page.get_image_rects(1342)[0];
for dpi in (300,400):
 cid=f'cms-compound-{dpi}'; out=O/(cid+'.png');p=page.get_pixmap(dpi=dpi,alpha=False);p.save(out);results.append(dict(id=cid,family='CMS',url='https://www.cms.gov/regulations-and-guidance/regulations-and-policies/quarterlyproviderupdates/downloads/dwnlds/cms1502fcpdf.pdf',page=8,dpi=dpi,dimensions=[p.width,p.height],box=[round(x*dpi/72) for x in r],complete=True,oracle={'embedded_rect':list(r),'embedded_size':[3813,1527],'compound':'Outer image includes title, footnote and compound table of 7 columns, header merged and 3 left-only footer rows. Not a rectangular authored target.'},sha256=sha(out),assets={'cms1502fc.pdf':sha(I/'cms1502fc.pdf')})); print(cid,p.width,p.height,flush=True)
(P/'frozen-cases.rebuilt.json').write_text(json.dumps({'protocol':'Full actual viewport at DPR2 or3; CMS whole actual PDF page. No detector consulted. Qualification requires two distinct source families, unmerged full rectangular grid with authored visible cell count equal, IoU>=.9 source target, ROI area <=.4, real table reader call; compound CMS tests exact parity only. All planned rows retained. No optimization if measured total parent HWM gain isn\'t material (>=20 MiB on at least two independent qualifying sources) or parity fails. Direct fresh crop strongest equivalent recipe. Assets offline pinned; DataTables only explicitly authored init, no site analytics.','cases':results},indent=2)+'\n')
