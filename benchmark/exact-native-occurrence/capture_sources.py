from pathlib import Path
from urllib.request import urlopen,Request
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright
import hashlib,json,math
P=Path('sources');sha=lambda b:hashlib.sha256(b).hexdigest();previous=json.loads(Path("capture-progress.json").read_text());files=previous["source_files"];failures=previous["failures"];captures=previous["captures"];roots={'https://picturepan2.github.io/spectre/elements/forms.html':'spectre-forms.html','https://picturepan2.github.io/spectre/elements/icons.html':'spectre-icons.html','https://getuikit.com/docs/form':'uikit-form.html'}
W,H=1100,2500

def fetch(url):
 if url in files:return (P/files[url]['file']).read_bytes(),files[url]['mime']
 assert urlparse(url).hostname in ('picturepan2.github.io','getuikit.com'),url
 if url in roots: name=roots[url];b=(P/name).read_bytes();m='text/html'
 else:
  name=sha(url.encode())[:18]+Path(urlparse(url).path).suffix
  if (P/name).exists():
   b=(P/name).read_bytes();m={".css":"text/css",".woff2":"font/woff2",".woff":"font/woff"}.get(Path(name).suffix,"application/octet-stream")
  else:
   with urlopen(Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=15)as r:b=r.read();m=r.headers.get_content_type()
   (P/name).write_bytes(b)
 files[url]={'file':name,'mime':m,'sha256':sha(b)};return b,m

def route(r):
 url=r.request.url
 if r.request.resource_type not in ('document','stylesheet','font') or urlparse(url).hostname not in ('picturepan2.github.io','getuikit.com'):r.abort();return
 try:b,m=fetch(url);r.fulfill(body=b,content_type=m)
 except Exception as e:failures[url]=str(e);r.abort()

def controls(page,selector,spectre):
 return page.locator(selector).evaluate_all('''(els,spectre)=>els.map((e,i)=>{let inp=spectre?e.parentElement.querySelector('input'):e;const b=e.getBoundingClientRect(),css=getComputedStyle(e),parent=e.parentElement;return {index:i,kind:inp?(spectre?parent.className:inp.className):'icon',checked:!!inp?.checked,disabled:!!inp?.disabled,box:[b.x,b.y,b.right,b.bottom],label:(parent.innerText||'').trim().slice(0,80),class:e.className,display:css.display,visibility:css.visibility}}).filter(x=>x.box[2]>x.box[0]&&x.box[3]>x.box[1]&&x.display!=='none'&&x.visibility!=='hidden')''',spectre)
with sync_playwright() as p:
 b=p.chromium.launch(executable_path=str(Path('chrome-headless-shell-linux64/chrome-headless-shell').resolve()),headless=True,args=['--no-sandbox','--disable-dev-shm-usage']);c=b.new_context(viewport={'width':W,'height':H},device_scale_factor=1,java_script_enabled=False);c.route('**/*',route);page=c.new_page()
 for family,url,selector,spectre in [('spectre',list(roots)[0],'i.form-icon',True),('uikit',list(roots)[2],'input.uk-checkbox,input.uk-radio',False)]:
  page.goto(url,wait_until='load',timeout=120000);page.evaluate('document.fonts.ready')
  if family=="uikit":
   # The source examples are hidden until the site activates the preview tab.
   # Activate exactly the first preview pane as UIkit would, keeping authored form markup and CSS.
   page.evaluate("document.querySelectorAll('.js-example .uk-switcher').forEach(s=>s.firstElementChild?.classList.add('uk-active'))")
   selector="input.uk-checkbox:visible,input.uk-radio:visible"
  els=page.locator(selector);assert els.count()>0
  visits=[(2,els.count()//2)] if family=="spectre" else [(0,0),(1,els.count()-1),(2,els.count()//2)]
  for j,index in visits:
   els.nth(index).scroll_into_view_if_needed();page.wait_for_timeout(100);a=controls(page,selector,spectre);onscreen=[x for x in a if 0<=x['box'][0]<x['box'][2]<=W and 0<=x['box'][1]<x['box'][3]<=H];path=f'{family}-{j}.png';page.screenshot(path=path,animations='disabled');print(family,j,len(onscreen),[(x['kind'],x['checked'],x['disabled'],[round(y,2)for y in x['box']])for x in onscreen],flush=True);captures.append({'family':family,'id':f'{family}-{j}','url':url,'path':path,'size':[W,H],'sha256':sha(Path(path).read_bytes()),'scroll_y':page.evaluate('window.scrollY'),'author_preview_activation':family=='uikit','authored':onscreen})
  Path('capture-progress.json').write_text(json.dumps({'source_files':files,'failures':failures,'captures':captures},indent=2)+'\n')
 page=c.new_page();page.set_viewport_size({'width':864,'height':457});svg=(P/'scatter.svg').read_text();page.set_content('<html><body style="margin:0;background:white">'+svg.replace('<?xml version="1.0" encoding="UTF-8" standalone="no"?>','')+'</body></html>');page.evaluate('document.fonts.ready');paths=page.locator('path[style*="fill:#4f81bd"]').evaluate_all('''es=>es.map((e,i)=>{let b=e.getBoundingClientRect();return {index:i,d:e.getAttribute('d'),box:[b.x,b.y,b.right,b.bottom]}})''');page.screenshot(path='scatter.png');print('scatter',len(paths),paths,flush=True);captures.append({'id':'scatter','family':'scatter','url':'https://commons.wikimedia.org/wiki/File:A_scatter_plot_without_missing_categories.svg','path':'scatter.png','size':[864,457],'sha256':sha(Path('scatter.png').read_bytes()),'authored':paths});b.close()
Path('capture-freeze.json').write_text(json.dumps({'source_files':files,'failures':failures,'captures':captures},indent=2)+'\n')
