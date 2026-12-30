from pathlib import Path
from urllib.request import urlopen,Request
from urllib.parse import urlparse
import hashlib,json,math,mimetypes
from playwright.sync_api import sync_playwright
P=Path('sources'); P.mkdir(exist_ok=True); files={}; failures={}; cases=[]
def sha(b):return hashlib.sha256(b).hexdigest()
def fetch(url):
    if url in files:return (P/files[url]['file']).read_bytes(),files[url]['mime']
    host=urlparse(url).hostname
    assert host in ('design-system.service.gov.uk','designsystem.digital.gov'),url
    name=sha(url.encode())[:16]+Path(urlparse(url).path).suffix
    if url=='https://designsystem.digital.gov/components/button/': b=(P/'uswds.html').read_bytes();m='text/html'
    else:
        with urlopen(Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=20) as r:b=r.read();m=r.headers.get_content_type()
    (P/name).write_bytes(b);files[url]={'file':name,'mime':m,'sha256':sha(b)};return b,m
def route(r):
    url=r.request.url
    if r.request.resource_type in ('script','xhr','fetch','media','websocket') or urlparse(url).hostname not in ('design-system.service.gov.uk','designsystem.digital.gov'):r.abort();return
    try:b,m=fetch(url);r.fulfill(body=b,content_type=m)
    except Exception as e:failures[url]=str(e);r.abort()
def dom(el):
    return el.evaluate('''e=>{const r=document.createRange(); r.selectNodeContents(e); const t=r.getBoundingClientRect(), b=e.getBoundingClientRect(), a=x=>[x.x,x.y,x.right,x.bottom];return {text:e.innerText.trim().replace(/\\s+/g,' '),bbox:a(t),element:a(b),font:getComputedStyle(e).fontFamily,background:getComputedStyle(e).backgroundColor}}''')
def bounds(b,w=1000,h=800,pad=0):return [max(0,math.floor(b[0])-pad),max(0,math.floor(b[1])-pad),min(w,math.ceil(b[2])+pad),min(h,math.ceil(b[3])+pad)]
def add(page,id,family,targets,roi,kind,mode):
    path=f'{id}.png'; page.screenshot(path=path,animations='disabled');b=Path(path).read_bytes();cases.append(dict(id=id,family=family,path=path,sha256=sha(b),size=[1000,800],targets=targets,roi=roi,kind=kind,eligible=mode))
with sync_playwright() as p:
 b=p.chromium.launch(executable_path=str(Path('chrome-headless-shell-linux64/chrome-headless-shell').resolve()),headless=True,args=['--no-sandbox','--disable-dev-shm-usage']); c=b.new_context(viewport={'width':1000,'height':800},device_scale_factor=1,java_script_enabled=False); c.route('**/*',route)
 page=c.new_page()
 for name in ('default','start','secondary','warning','inverse','disabled','secondary-combo'):
    url=f'https://design-system.service.gov.uk/components/button/{name}/index.html'; page.goto(url,wait_until='load',timeout=120000);page.evaluate('document.fonts.ready'); ls=page.locator('button.govuk-button,a.govuk-button').all(); ts=[dom(x) for x in ls if x.is_visible()];print(name,ts,flush=True); assert ts
    if name=='secondary-combo':
      roi=bounds([min(t['element'][0] for t in ts),min(t['element'][1] for t in ts),max(t['element'][2] for t in ts),max(t['element'][3] for t in ts)],pad=3);add(page,'govuk-group','govuk',ts,roi,'real_sparse','sparse');continue
    t=ts[0]; add(page,'govuk-'+name,'govuk',[t],bounds(t['element'],pad=3),'real_line','line');add(page,'govuk-'+name+'-tight','govuk',[t],bounds(t['bbox'],pad=3),'real_tight','line')
 page.goto('https://designsystem.digital.gov/components/button/',wait_until='load',timeout=180000);page.evaluate('document.fonts.ready')
 els=page.locator('#button-preview-content button.usa-button:not(.usa-accordion__button)').all(); print('USWDS buttons',len(els),flush=True)
 for style in range(4):
    subs=els[7*style:7*style+7];subs[0].scroll_into_view_if_needed();page.wait_for_timeout(100);ts=[dom(x) for x in subs];print(style,ts,flush=True)
    for idx in (0,1,2):
      e=subs[idx];e.scroll_into_view_if_needed();t=dom(e); add(page,f'uswds-{style}-{idx}','uswds',[t],bounds(t['element'],pad=3),'real_line','line')
    if style in (0,1):
      subs[0].scroll_into_view_if_needed();ts=[dom(x) for x in subs]; roi=bounds([min(t['element'][0] for t in ts),min(t['element'][1] for t in ts),max(t['element'][2] for t in ts),max(t['element'][3] for t in ts)],pad=3);add(page,f'uswds-group-{style}','uswds',ts,roi,'real_sparse','sparse')
 b.close()
Path('ui-freeze.json').write_text(json.dumps({'sources':files,'failures':failures,'cases':cases},indent=2,ensure_ascii=False)+'\n')
