"""Actual source tables, DOM geometry oracle frozen before BlindSight calls."""
from pathlib import Path
import hashlib,json,math,io
from playwright.sync_api import sync_playwright
from PIL import Image,ImageDraw,ImageFont
P=Path(__file__).resolve().parent;I=P/'inputs';O=P/'rasters';O.mkdir(exist_ok=True);sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
B=P.parent/'literal-text-study/chrome-headless-shell-linux64/chrome-headless-shell'
M='https://fixture.invalid/mdn/'
NLM='https://www.nlm.nih.gov/web/documentation/TemplateDocumentation/table_scenarios.html'
NASA='https://nssdc.gsfc.nasa.gov/planetary/factsheet/'
NOAA='https://www.weather.gov/fwd/dallasloveclimatology'
cases=[
 dict(id='nasa-planets',family='NASA',url=NASA,assets={NASA:'nasa-planets.html'},selector='table',index=0,expected_use='separated visible data grid'),
 *[dict(id='nlm-'+str(i),family='NLM',url=NLM,assets={NLM:'nlm-tables.html','https://www.nlm.nih.gov/home_assets/uswds/css/styles.css':'nlm-styles.css'},selector='table',index=i,expected_use='borderless negative' if i==0 else 'fully ruled budget grid') for i in range(4)],
 dict(id='mdn-spending',family='MDN',url=M+'advanced/spending-record-finished.html',assets={M+'advanced/spending-record-finished.html':'mdn-spending-finished.html',M+'advanced/minimal-table.css':'mdn-advanced.css'},selector='table',index=0,expected_use='merged footer, rough grid only'),
 dict(id='mdn-items',family='MDN',url=M+'advanced/items-sold.html',assets={M+'advanced/items-sold.html':'mdn-items-sold.html',M+'advanced/minimal-table.css':'mdn-advanced.css'},selector='table',index=0,expected_use='merged row/col headers, not semantic cells'),
 dict(id='mdn-nested',family='MDN',url=M+'advanced/nested-tables.html',assets={M+'advanced/nested-tables.html':'mdn-nested.html',M+'advanced/minimal-table.css':'mdn-advanced.css'},selector='#table1',index=0,expected_use='nested structure control'),
 dict(id='mdn-borderless',family='MDN',url=M+'accessibility/css/table-css.html',assets={M+'accessibility/css/table-css.html':'mdn-borderless.html'},selector='table',index=0,expected_use='outer-border/no complete cell rulings control'),
 dict(id='mdn-punk',family='MDN',url=M+'css/styling-boxes/styling-tables/punk-bands-complete.html',assets={M+'css/styling-boxes/styling-tables/punk-bands-complete.html':'mdn-punk.html',M+'css/styling-boxes/styling-tables/style.css':'mdn-punk.css'},selector='table',index=0,expected_use='styled outer rules/no complete cell rulings'),
 dict(id='noaa-normals',family='NOAA',url=NOAA,assets={NOAA:'noaa-normals.html','https://www.weather.gov/css/weatherstyle.css':'noaa-weather.css','https://www.weather.gov/css/template.css':'noaa-template.css'},selector='table',index=0,row_limit=5,expected_use='first authored normals section, merged headers and separated cells control'),
]
J="""(t,limit)=>{
 const all=Array.from(t.rows).filter(r=>r.closest('table')===t), rows=limit?all.slice(0,limit):all, occupied=[], out=[];
 for(let ri=0;ri<rows.length;ri++){
  occupied[ri] ||= [];let col=0;
  for(const e of rows[ri].cells){
   while(occupied[ri][col])col++;
   let rs=e.rowSpan===0?all.length-ri:e.rowSpan, cs=e.colSpan,r=e.getBoundingClientRect(),style=getComputedStyle(e);
   for(let y=ri;y<Math.min(rows.length,ri+rs);y++){occupied[y] ||= [];for(let x=col;x<col+cs;x++)occupied[y][x]=true}
   let borders=['Top','Right','Bottom','Left'].map(k=>({width:parseFloat(style['border'+k+'Width']),style:style['border'+k+'Style'],color:style['border'+k+'Color']}));
   out.push({row:ri,col,rowspan:rs,colspan:cs,rect:[r.left+scrollX,r.top+scrollY,r.right+scrollX,r.bottom+scrollY],borders});col+=cs;
  }
 }
 const cols=Math.max(...occupied.map(r=>r.length)), merged=out.some(e=>e.rowspan>1||e.colspan>1), ragged=occupied.some(a=>Array.from({length:cols},(_,i)=>!a[i]).some(Boolean));
 const nested=!!t.querySelector('table');
 let style=getComputedStyle(t), allSides=out.every(e=>e.borders.every(b=>b.width>0&&b.style!=='none'&&b.style!=='hidden'));
 return {rows:rows.length,total_rows:all.length,cols,merged,ragged,nested,all_cell_borders:allSides,border_collapse:style.borderCollapse,border_spacing:style.borderSpacing,scroll:[scrollX,scrollY],cells:out}; }"""
out=[]
with sync_playwright() as pw:
 for c in cases:
  b=pw.chromium.launch(executable_path=str(B),headless=True,chromium_sandbox=True,args=['--disable-dev-shm-usage','--disable-background-networking'])
  x=b.new_context(viewport={'width':1600,'height':1400},device_scale_factor=1,locale='en-US',color_scheme='light',java_script_enabled=False,service_workers='block',reduced_motion='reduce')
  served=set()
  def route(r):
   p=c['assets'].get(r.request.url)
   if p is None:r.abort();return
   f=I/p;served.add(p);r.fulfill(status=200,content_type='text/css' if f.suffix=='.css' else 'text/html',body=f.read_bytes())
  x.route('**/*',route);page=x.new_page();page.goto(c['url'],wait_until='load');page.evaluate('document.fonts.ready')
  target=page.locator(c['selector']).nth(c['index']);assert target.count()==1,(c['id'],target.count())
  target.evaluate('(e)=>e.scrollIntoView({block:"start",behavior:"instant"})');w=target.evaluate(J,c.get('row_limit',0))
  cells=w['cells'];assert cells
  rect=[min(z['rect'][0] for z in cells),min(z['rect'][1] for z in cells),max(z['rect'][2] for z in cells),max(z['rect'][3] for z in cells)]
  sx,sy=w['scroll'];viewport_rect=[rect[0]-sx,rect[1]-sy,rect[2]-sx,rect[3]-sy]
  assert 0<=viewport_rect[0]<viewport_rect[2]<=1600 and 0<=viewport_rect[1]<viewport_rect[3]<=1400,(c['id'],viewport_rect)
  clip=[max(0,math.floor(viewport_rect[0])-12),max(0,math.floor(viewport_rect[1])-12),min(1600,math.ceil(viewport_rect[2])+12),min(1400,math.ceil(viewport_rect[3])+12)]
  f=O/(c['id']+'.png');screen=page.screenshot(animations='disabled',caret='hide')
  with Image.open(io.BytesIO(screen)) as im:im.crop(tuple(clip)).save(f)
  with Image.open(f) as im:assert im.size==(clip[2]-clip[0],clip[3]-clip[1]),(c['id'],im.size,clip)
  w['grid_box']=[viewport_rect[0]-clip[0],viewport_rect[1]-clip[1],viewport_rect[2]-clip[0],viewport_rect[3]-clip[1]]
  for z in cells:z['box']=[z['rect'][0]-sx-clip[0],z['rect'][1]-sy-clip[1],z['rect'][2]-sx-clip[0],z['rect'][3]-sy-clip[1]];del z['rect']
  typ='nested' if w['nested'] else 'merged/ragged' if w['merged'] or w['ragged'] else 'no complete rulings' if not w['all_cell_borders'] else 'ruled' if w['border_collapse']=='collapse' or w['border_spacing']=='0px 0px' else 'separated'
  out.append({**c,'browser':b.version,'source_sha256':{p:sha(I/p) for p in c['assets'].values()},'served':sorted(served),'raster':f.name,'sha256':sha(f),'size':[clip[2]-clip[0],clip[3]-clip[1]],'clip':clip,'category':typ,'oracle':w})
  print(c['id'],typ,w['rows'],w['cols'],len(cells),clip,flush=True);b.close()
im=Image.new('RGB',(600,400),'white');ImageDraw.Draw(im).text((30,30),'No table here.',font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',20),fill='black');f=O/'blank-control.png';im.save(f);out.append({'id':'blank-control','family':'authored control','category':'no table','raster':f.name,'size':list(im.size),'sha256':sha(f)})
manifest={'protocol':'Freeze actual government data and independently authored MDN/NLM public examples before invoking BlindSight. Exact DOM cell boxes/rows/logical columns/physical border styles, classify complete collapsed ruling vs separated/merged/nested/negative. Selected known visible viewport region of each table with up to12px margin, no source border edits, external resources blocked. NOAA first five authored rows only (merged section); no semantic cell reconstruction or complete row/column claim for merged controls. Score normal ruled or separated visible authored grids by exact rows/cols and outer-box IoU >=0.90; treat complex/negative separately. Require at least two independently authored source families with qualified measured geometry and actual per-request mixed-install benefit before recommending new table-specific no-cell-OCR selection. Compare base-only 0.45, OCR-enabled current and scratch explicitly skip table reader (not shipped), observe real Tesseract launches, engine errors, time/bytes, geometry exact and mixed general OCR unchanged. No default changes or global model-free promise.','mdn_commit':'21973263ba859ff3477919087b488157f9d618a6','sources':out}
(P/'freeze.json').write_text(json.dumps(manifest,indent=2)+'\n');print('freeze',sha(P/'freeze.json'))
