from pathlib import Path
import hashlib,json,math
from PIL import Image
from playwright.sync_api import sync_playwright
P=Path('../ocr-layout-study').resolve();out=Path('inputs');out.mkdir(exist_ok=True);freeze=json.loads((P/'ui-freeze.json').read_text());sha=lambda b:hashlib.sha256(b).hexdigest()
url='https://designsystem.digital.gov/components/button/'
with sync_playwright() as pl:
 browser=pl.chromium.launch(executable_path=str(P/'chrome-headless-shell-linux64/chrome-headless-shell'),headless=True,args=['--no-sandbox','--disable-dev-shm-usage']);ctx=browser.new_context(viewport={'width':3840,'height':2160},device_scale_factor=1,java_script_enabled=False);missing=[]
 def route(r):
  q=r.request.url;v=freeze['sources'].get(q)
  if v is None:
   if r.request.resource_type in ('document','stylesheet','font'):missing.append(q)
   r.abort();return
  b=(P/'sources'/v['file']).read_bytes();assert sha(b)==v['sha256'];r.fulfill(body=b,content_type=v['mime'])
 ctx.route('**/*',route);page=ctx.new_page();page.goto(url,wait_until='load');page.evaluate('document.fonts.ready');button=page.locator('#button-preview-content button.usa-button').first;button.scroll_into_view_if_needed();b=button.bounding_box();assert not missing,missing;page.screenshot(path=str(out/'uswds4k.png'),animations='disabled');browser.close()
w,h=3840,2160;box=[math.floor(b['x']),math.floor(b['y']),math.ceil(b['x']+b['width']),math.ceil(b['y']+b['height'])];assert 0<=box[0]<box[2]<=w and 0<=box[1]<box[3]<=h
im=Image.open(out/'uswds4k.png').convert('RGB');crop=im.crop(box);x,y=box[0]+2,box[1]+2;old=im.getpixel((x,y));new=((old[0]+1)%256,old[1],old[2]);im.putpixel((x,y),new);im.save(out/'uswds4k-edited.png');
# Actual smaller source screenshots from prior public OCR study, plus native edge and singleton controls.
for id in ('uswds-0-0','govuk-default'):
 src=next(c for c in freeze['cases'] if c['id']==id);p=P/src['path'];assert sha(p.read_bytes())==src['sha256'];(out/(id+'.png')).write_bytes(p.read_bytes())
Image.new('RGB',(1,1),(17,34,51)).save(out/'one.png');a=Image.new('RGB',(2,2),'black');a.putpixel((0,1),(17,34,51));a.putpixel((1,1),(17,34,51));a.save(out/'edge.png')
meta={'source_url':url,'source_manifest_sha256':sha((P/'ui-freeze.json').read_bytes()),'source_hashes':{q:v for q,v in freeze['sources'].items() if q.startswith('https://designsystem.digital.gov')},'native_size':[w,h],'box_pixels':box,'crop':[box[0]/w,box[1]/h,box[2]/w,box[3]/h],'edit':{'point':[x,y],'before':old,'after':new},'expected_exact_changed':1,'expected_tolerance1_changed':0,'files':{x.name:sha(x.read_bytes())for x in out.glob('*.png')}}
Path('real-freeze.json').write_text(json.dumps(meta,indent=2)+'\n');print(box,old,new,meta['files'])
