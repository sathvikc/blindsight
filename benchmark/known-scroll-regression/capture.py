from playwright.sync_api import sync_playwright
from urllib.request import urlopen,Request
from urllib.parse import urlparse
from pathlib import Path
import hashlib,json
root=Path('.')
sha=lambda b: hashlib.sha256(b).hexdigest()
sites={'picnic':'https://picnicss.com/documentation','milligram':'https://milligram.io/'}
assets={}
errors=[]
captures=[]
def route(r):
 u=r.request.url
 if r.request.resource_type in ('script','xhr','fetch','websocket','media') or urlparse(u).scheme not in ('https','http'):
  r.abort();return
 if not any(urlparse(u).hostname==urlparse(v).hostname for v in sites.values()):
  r.abort(); errors.append([u,'external blocked']);return
 try:
  if u not in assets:
   with urlopen(Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=20) as f:
    b=f.read(4000001)
    if len(b)>4000000: raise ValueError('asset cap')
    assets[u]=(b,f.headers.get('Content-Type','application/octet-stream'))
    (root/'sources'/sha(b)).write_bytes(b)
  b,t=assets[u];r.fulfill(status=200,body=b,content_type=t)
 except Exception as e:
  errors.append([u,str(e)]);r.abort()
with sync_playwright() as p:
 browser=p.chromium.launch(executable_path=str((root/'chrome-headless-shell-linux64/chrome-headless-shell').resolve()),args=['--no-sandbox'])
 for name,url in sites.items():
  for label,w,h,y in [('base',1024,720,400),('p1',1024,720,401),('p4',1024,720,404),('p16',1024,720,416),('p180',1024,720,580),('short',1024,600,416),('mobile',390,720,580)]:
   page=browser.new_page(viewport={'width':w,'height':h},device_scale_factor=1,java_script_enabled=False)
   page.route('**/*',route)
   try:
    page.goto(url,wait_until='load',timeout=90000)
    page.evaluate('(y)=>window.scrollTo(0,y)',y);page.wait_for_timeout(250)
    geo=page.evaluate("""()=>({scroll:scrollY,width:innerWidth,height:innerHeight,doc:document.documentElement.scrollHeight,title:document.title,top:[...document.querySelectorAll('*')].flatMap(e=>{let s=getComputedStyle(e),r=e.getBoundingClientRect();return ['fixed','sticky'].includes(s.position)&&r.width>=innerWidth*.9&&r.top<=8&&r.bottom>0?[{tag:e.tagName,cls:e.className.toString()||'',top:r.top,bottom:r.bottom}]:[]})})""")
    f=root/'raster'/f'{name}-{label}.png';page.screenshot(path=str(f));captures.append(dict(site=name,label=label,file=str(f),sha=sha(f.read_bytes()),**geo));print(name,label,geo,flush=True)
   except Exception as ex: errors.append([name,label,str(ex)])
   finally: page.close()
 browser.close()
(root/'captures.json').write_text(json.dumps(dict(captures=captures,assets={u:{'sha':sha(b),'type':t} for u,(b,t) in assets.items()},errors=errors),indent=2))
