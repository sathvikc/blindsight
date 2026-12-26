"""Capture actual browser renders of pinned public source assets, before any matcher."""
from __future__ import annotations
import base64,csv,hashlib,html,io,json,math
from pathlib import Path
import sys
from PIL import Image
from playwright.sync_api import sync_playwright
HERE=Path(__file__).resolve().parent
RAW,OUT,CHROME=map(lambda p:Path(p).resolve(),sys.argv[1:4])
OUT.mkdir(parents=True,exist_ok=True)
W,H=640,480
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def esc(v):return html.escape(v)
def content(row):
    p=RAW/(row['id']+'.src');assert sha(p)==row['sha256']
    raw=p.read_bytes()
    if row['kind']=='csv':
        values=list(csv.reader(io.StringIO(raw.decode('utf-8-sig'))))
        return '<table><thead><tr>'+''.join('<th>'+esc(v)+'</th>' for v in values[0])+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+esc(v)+'</td>' for v in line)+'</tr>' for line in values[1:140])+'</tbody></table>'
    if row['kind']=='code':
        lines=raw.decode('utf-8').splitlines()[:260]
        return '<pre>'+esc('\n'.join(f'{i:3d}  {line.expandtabs(4)}' for i,line in enumerate(lines,1)))+'</pre>'
    with Image.open(p) as im:
        w,h=im.size
        scale=max(1,1536/w,1152/h)
        img=im.convert('RGB');buf=io.BytesIO();img.save(buf,format='PNG')
    return f'<img width="{round(w*scale)}" height="{round(h*scale)}" src="data:image/png;base64,{base64.b64encode(buf.getvalue()).decode()}">'
CSS='''
* { box-sizing:border-box }
html,body { margin:0; width:100%; height:100%; overflow:hidden; background:white }
main { width:100vw; height:100vh; overflow:scroll; scrollbar-width:none; overscroll-behavior:none }
main::-webkit-scrollbar { display:none }
table { border-collapse:separate; border-spacing:0; white-space:nowrap; font:14px Arial,sans-serif; color:#202938 }
td,th { padding:9px 14px; text-align:left; border-right:1px solid #bdc7d3; border-bottom:1px solid #bdc7d3 }
th { background:#dce6ef; color:#182a41 }
tbody tr:nth-child(even) td { background:#f2f7fb }
pre { margin:0; padding:18px; width:max-content; min-width:100%; font:20px/28px monospace; color:#25313e; background:#fdfdfd; white-space:pre; tab-size:4 }
img { display:block; max-width:none }
body.sticky th { position:sticky; top:0; z-index:2 }
body.sticky td:first-child { position:sticky; left:0; z-index:1; background:#dbe8f2 }
body.sticky th:first-child { z-index:3; left:0 }
.hud { position:fixed; z-index:10; background:#26384a; color:white; font:14px Arial; display:flex; align-items:center; justify-content:center }
#top { left:0; right:0; top:0; height:42px }
#left { left:0; top:42px; bottom:0; width:68px; writing-mode:vertical-rl }
'''
def document(body,sticky=False,kind=''):
    overlay='<div class="hud" id="top">Preview · fixed toolbar</div><div class="hud" id="left">Fixed panel · scroll area</div>' if sticky and kind!='csv' else ''
    return '<!doctype html><meta charset="utf-8"><style>'+CSS+'</style><body class="'+('sticky' if sticky else '')+'"><main>'+body+'</main>'+overlay+'</body>'
sources=json.loads((HERE/'sources.json').read_text())
captures={};pairs=[];layouts={}
def capture(page,x,y):
    actual=page.evaluate('([x,y])=>{const m=document.querySelector("main");m.scrollTo(x,y);return [m.scrollLeft,m.scrollTop]}',[x,y])
    page.evaluate('()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))')
    name=f'v{len(captures):03}.png'
    path=OUT/name
    page.screenshot(path=str(path),animations='disabled')
    assert Image.open(path).size==(W,H)
    assert page.evaluate('()=>[document.querySelector("main").scrollLeft,document.querySelector("main").scrollTop]')==actual
    captures[name]={'sha256':sha(path),'scroll':actual,'size':[W,H]}
    return name
def add(a,b,source,kind,expected):
    s=captures[a]['scroll'];t=captures[b]['scroll']
    offset=[t[0]-s[0],t[1]-s[1]] if expected=='aligned' else None
    if offset is not None:
        dx,dy=offset
        assert abs(dx)>=64 and W-abs(dx)>=128 and H-abs(dy)>=128, (source,kind,offset)
        first=[max(0,dx),max(0,dy),min(W,W+dx),min(H,H+dy)]
        second=[max(0,-dx),max(0,-dy),min(W,W-dx),min(H,H-dy)]
    else:first=second=None
    pairs.append(dict(id=f'p{len(pairs):02}',first=a,second=b,source=source,kind=kind,expected=expected,offset=offset,first_overlap=first,second_overlap=second))
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=str(CHROME),headless=True,chromium_sandbox=True,args=['--disable-background-networking','--disable-sync','--no-first-run'])
    context=browser.new_context(viewport={'width':W,'height':H},device_scale_factor=1,service_workers='block',color_scheme='light')
    context.route('**/*',lambda route:route.abort())
    page=context.new_page()
    origins={}
    for row in sources:
        k=row['id'];body=content(row)
        page.set_content(document(body,False,row['kind']))
        page.evaluate('document.fonts.ready')
        page.evaluate('()=>Promise.all([...document.images].map(i=>i.decode()))')
        mx,my=page.evaluate('()=>{const m=document.querySelector("main");return [m.scrollWidth-m.clientWidth,m.scrollHeight-m.clientHeight]}')
        layouts[k]={'plain_extent':[mx,my]}
        if mx<80 or my<300:
            layouts[k]['excluded_reason']='insufficient actual scroll range';continue
        a=capture(page,0,0);origins[k]=a
        add(a,capture(page,min(190,mx),0),k,'horizontal_forward','aligned')
        high=min(315,mx);a2=capture(page,high,90)
        add(a2,capture(page,high-min(173,high),90),k,'horizontal_reverse','aligned')
        low=min(110,max(0,mx-80));high=min(low+170,mx)
        add(capture(page,low,80),capture(page,high,230),k,'diagonal_forward','aligned')
        high=min(390,mx);low=high-min(160,high)
        add(capture(page,high,300),capture(page,low,110),k,'diagonal_reverse','aligned')
        add(a,capture(page,min(420,mx),220),k,'larger_displacement','aligned')
        add(a,capture(page,0,0),k,'zero_repeat','identical')
        if mx>=W+20: add(a,capture(page,W+20,0),k,'no_overlap_x','abstain')
        elif my>=H+20:add(a,capture(page,0,H+20),k,'no_overlap_y','abstain')
        else:layouts[k]['no_overlap_not_feasible']=True
        page.set_content(document(body,True,row['kind']))
        page.evaluate('document.fonts.ready');page.evaluate('()=>Promise.all([...document.images].map(i=>i.decode()))')
        mx2,my2=page.evaluate('()=>{const m=document.querySelector("main");return [m.scrollWidth-m.clientWidth,m.scrollHeight-m.clientHeight]}')
        layouts[k]['sticky_extent']=[mx2,my2]
        add(capture(page,0,0),capture(page,min(180,mx2),160),k,'sticky_diagonal','aligned')
    ks=list(origins)
    for i in range(0,len(ks)-1,2):
        add(origins[ks[i]],origins[ks[i+1]],ks[i]+'+'+ks[i+1],'unrelated_sources','abstain')
    # A controlled actual browser repeat of a genuine source raster fragment:
    # periodic ambiguity test, not a separately authored repetitive page.
    with Image.open(OUT/origins[ks[0]]) as im:
        tile=im.crop((120,80,280,200));buf=io.BytesIO();tile.save(buf,format='PNG')
    url=base64.b64encode(buf.getvalue()).decode()
    repeat=f'<div style="width:1800px;height:1600px;background-image:url(data:image/png;base64,{url});background-repeat:repeat"></div>'
    page.set_content(document(repeat))
    add(capture(page,0,0),capture(page,74,81),'controlled-repeat','periodic_ambiguity','abstain')
    # Fixed chrome changes with no content displacement.
    page.set_content(document(content(sources[0]),True,'code'))
    aa=capture(page,0,0);page.locator('#top').evaluate('(e)=>e.textContent="Different toolbar label · no scroll"');bb=capture(page,0,0)
    add(aa,bb,'controlled-overlay','no_motion_changed_overlay','abstain')
    browser_version=browser.version
    browser.close()
# Dimension mismatch controlled from actual captured raster.
name=f'v{len(captures):03}.png'
with Image.open(OUT/origins[ks[0]]) as im:im.crop((0,0,620,460)).save(OUT/name)
captures[name]={'sha256':sha(OUT/name),'scroll':None,'size':[620,460]}
add(origins[ks[0]],name,'controlled-crop','dimension_mismatch','abstain')
manifest={'source_manifest_sha256':sha(HERE/'sources.json'),'capture_script_sha256':sha(Path(__file__)),
          'browser':browser_version,'chromium_sandbox':True,'viewport':[W,H],'device_scale_factor':1,'layouts':layouts,'captures':captures,'pairs':pairs}
f=HERE/'freeze.json'
data=json.dumps(manifest,indent=2)+'\n'
if f.exists():assert f.read_text()==data,'capture freeze differs'
else:f.write_text(data)
print(browser_version,len(captures),'captures',len(pairs),'pairs',sha(f),layouts,flush=True)
