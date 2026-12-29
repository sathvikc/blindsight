"""Replay real fixed-coordinate cases and previous salient outputs on installed wheels."""
from __future__ import annotations
import argparse,hashlib,json,os,struct,subprocess,sys,zlib
from pathlib import Path
import jsonschema
import numpy as np
from PIL import Image
from scipy import ndimage


def run(target,args,stdin=None,strict=False):
    env={**os.environ,'PYTHONPATH':str(target),'BLINDSIGHT_MCP_JSON_ONLY':'1' if strict else '0'}
    return subprocess.run([sys.executable,*args],input=stdin,text=True,env=env,capture_output=True,check=True,timeout=180).stdout


def api(target,name,items):
    script=f'import json,sys;from blindsight import {name} as f;print(json.dumps([f(**x) for x in json.load(sys.stdin)]))'
    return json.loads(run(target,['-c',script],json.dumps(items)))


def mcp(target,name,items,protocol='2025-06-18',strict=True):
    msgs=[{'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':protocol,'capabilities':{},'clientInfo':{'name':'pixel-replay','version':'1'}}},{'jsonrpc':'2.0','method':'notifications/initialized'},{'jsonrpc':'2.0','id':2,'method':'tools/list'}]
    for i,args in enumerate(items,3):msgs.append({'jsonrpc':'2.0','id':i,'method':'tools/call','params':{'name':name,'arguments':{**args,'format':'json'}}})
    results=[json.loads(line)['result'] for line in run(target,['-m','blindsight.mcp_server'],''.join(json.dumps(x)+'\n' for x in msgs),strict).splitlines()]
    schema=next(t for t in results[1]['tools'] if t['name']==name).get('outputSchema');out=[]
    for r in results[2:]:
        assert not r['isError'],r;d=json.loads(r['content'][0]['text'])
        if protocol=='2025-06-18':assert d==r['structuredContent']
        if strict and protocol=='2025-06-18':jsonschema.validate(d,schema)
        out.append(d)
    return out


def cli(target,name,items):
    out=[]
    for c in items:
        if name=='compare_pixel_changes':
            cmd=[c['first'],'--compare-pixels-to',c['second']]
            if 'crop' in c:cmd+=['--crop',*map(str,c['crop'])]
        else:cmd=[c['query'],'--compare-to',c['reference']]
        out.append(json.loads(run(target,['-m','blindsight',*cmd,'-f','json'])))
    return out


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def rgb(path):
    with Image.open(path) as im:return np.asarray(im.convert('RGB')).copy()


def oracle(item,result):
    a,b=rgb(item['first']),rgb(item['second']);assert a.shape==b.shape
    h,w=a.shape[:2];assert result['first_size']==result['second_size']==[w,h]
    if 'crop' in item:
        x0,y0,x1,y1=[round(v*d) for v,d in zip(item['crop'],(w,h,w,h))]
        assert result['region']=={'original_width':w,'original_height':h,'box_pixels':[x0,y0,x1,y1]}
        a,b=a[y0:y1,x0:x1],b[y0:y1,x0:x1];assert result['coordinate_frame']=='crop-local-decoded-image-pixel-edges'
    else:assert 'region' not in result and result['coordinate_frame']=='decoded-image-pixel-edges'
    h,w=a.shape[:2];mask=np.any(a!=b,axis=2);labels,n=ndimage.label(mask,structure=np.ones((3,3),np.uint8));counts=np.bincount(labels.ravel())
    assert result['image_size']==[w,h] and result['changed_pixels']==int(mask.sum()) and result['changed_fraction']==float(mask.mean()) and result['components']==n
    regions=[]
    for i,s in enumerate(ndimage.find_objects(labels),1):
        yy,xx=s;regions.append({'box_pixels':[xx.start,yy.start,xx.stop,yy.stop],'pixels':int(counts[i]),'bbox':[xx.start/w,yy.start/h,xx.stop/w,yy.stop/h]})
    regions.sort(key=lambda r:(r['box_pixels'][1],r['box_pixels'][0],r['box_pixels'][3],r['box_pixels'][2],r['pixels']))
    assert result['regions']==(regions if n<=128 else []) and result['regions_complete']==(n<=128)
    assert result['status']==('compared' if n<=128 else 'component_cap')


def generate_controls(work):
    work.mkdir(exist_ok=True);a=np.zeros((30,30,3),np.uint8);Image.fromarray(a).save(work/'black.png')
    points=[(y,x) for y in range(0,30,2) for x in range(0,30,2)]
    for y,x in points[:128]:a[y,x]=255
    Image.fromarray(a).save(work/'cap128.png');y,x=points[128];a[y,x]=255;Image.fromarray(a).save(work/'cap129.png')
    # Actual raw 16-bit samples, including RGB/RGBA whose Pillow images can appear 8-bit.
    def chunk(t,data):return struct.pack('>I',len(data))+t+data+struct.pack('>I',zlib.crc32(t+data)&0xffffffff)
    for color,channels in ((0,1),(2,3),(4,2),(6,4)):
        raw=b'\0'+b'\0\x01'*channels*30
        data=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',30,1,16,color,0,0,0))+chunk(b'IDAT',zlib.compress(raw))+chunk(b'IEND',b'')
        (work/f'depth16-{color}.png').write_bytes(data)
    Image.new('CMYK',(30,30)).save(work/'cmyk.jpg')
    Image.new('RGB',(30,30)).save(work/'opaque.jpg')
    Image.new('RGB',(30,30)).save(work/'opaque.webp',lossless=True)
    Image.new('RGB',(30,30)).save(work/'opaque.gif')
    p=Image.new('P',(30,30),1);p.putpalette([99,0,0,0,0,0]+[0]*762);p.save(work/'opaque-palette.png',bits=1,transparency=0)
    p.putpixel((29,29),0);p.save(work/'nonopaque-palette.png',bits=1,transparency=0)
    return work


def main():
    p=argparse.ArgumentParser()
    for n in ('ui','form','color','controls','before','after','out'):p.add_argument(n,type=Path)
    a=p.parse_args();before,after=a.before.resolve(),a.after.resolve();ui,form,color=(x.resolve() for x in (a.ui,a.form,a.color));controls=generate_controls(a.controls.resolve())
    repo=Path(__file__).resolve().parent;uf=json.load(open(repo.parent/'responsive-ui-audit/freeze.json'));ff=json.load(open(repo/'freeze.json'))
    for root,f in ((ui,uf),(form,ff)):
        for c in f['cases']:assert sha(root/(c['id']+'.png'))==c['sha256']
        assert sha(root/'unrelated.png')==f['negative']['sha256']
    prior=json.load(open(repo/'proof.json'));assert all(sha(form/(n+'.png'))==s for n,s in prior['alpha_files'].items())
    rows=[]
    def add(id,first,second,crop=None,reason=None):
        args={'first':str(first),'second':str(second)}
        if crop is not None:args['crop']=crop
        rows.append((id,args,reason))
    # Each real family is replayed full and at a frozen same-native ROI.
    for root,ids,base,box in ((ui,['identical','recolor','hide-label','move','scroll','narrow','unrelated'],'wide',[36,553,134,601]),
                             (form,['equal','character','one-pixel-line','focused','different-size','unrelated'],'base',[30,85,970,125])):
        for id in ids:
            reason='different_dimensions' if id in ('narrow','different-size') else None
            for crop in (None,[box[0]/1000,box[1]/800,box[2]/1000,box[3]/800]):
                add(root.name+':'+id+(':crop' if crop else ':full'),root/(base+'.png'),root/(id+'.png'),crop,reason)
    add('opaque-rgba',form/'base.png',form/'opaque-rgba.png')
    add('hidden-rgb',form/'hidden_a.png',form/'hidden_b.png',reason='nonopaque_image')
    add('partial-alpha',form/'hidden_b.png',form/'partial.png',reason='nonopaque_image')
    add('alpha-outside-crop',form/'base.png',form/'partial.png',crop=[0,0,.1,.1],reason='nonopaque_image')
    for name in ('cap128','cap129','opaque','opaque-palette'):
        files=list(controls.glob(name+'.*'));assert files
        for f in files:add(f.name,controls/'black.png',f)
    add('nonopaque-palette-outside-crop',controls/'black.png',controls/'nonopaque-palette.png',crop=[0,0,.5,.5],reason='nonopaque_image')
    add('cmyk',controls/'black.png',controls/'cmyk.jpg',reason='unsupported_mode')
    for type in (0,2,4,6):add('depth16-'+str(type),controls/'black.png',controls/f'depth16-{type}.png',reason='unsupported_sample_depth')
    for name,reason in [('bytes-cap.png','source_bytes_cap'),('side-cap.png','input_cap'),('area-cap.png','input_cap'),('unsupported.tiff','unsupported_format'),('animated.gif','animated_image')]:
        add(name,form/'base.png',color/name,crop=[0,0,.5,.5],reason=reason)
    for name in ('native.jpg','icc.png'):
        add('same-'+name,color/name,color/name)
    items=[args for _,args,_ in rows];observed=api(after,'compare_pixel_changes',items)
    assert observed==cli(after,'compare_pixel_changes',items)==mcp(after,'compare_pixel_changes',items)==mcp(after,'compare_pixel_changes',items,strict=False)==mcp(after,'compare_pixel_changes',items,protocol='2024-11-05',strict=False)
    receipt=[]
    for (id,item,reason),r in zip(rows,observed):
        if reason:
            assert r['status']=='abstain' and r['reason']==reason and r['changed_pixels'] is None and not r['regions_complete'] and r['regions']==[],(id,r)
        else:oracle(item,r)
        receipt.append({'case':id,'status':r['status'],'changed_pixels':r['changed_pixels'],'components':r['components'],'reason':r.get('reason'),'sha256':digest(r),'all_transports_exact':True,'independent_oracle':reason is None})
        print(id,r['status'],r['changed_pixels'],r.get('reason'),flush=True)
    old_items=[{'query':str(root/(id+'.png')),'reference':str(root/(base+'.png'))} for root,ids,base in ((ui,['identical','recolor','hide-label','move','scroll','narrow','unrelated'],'wide'),(form,['equal','character','one-pixel-line','focused','different-size','unrelated'],'base')) for id in ids]
    old=api(before,'compare_images',old_items);new=api(after,'compare_images',old_items)
    assert old==new==cli(after,'compare_images',old_items)==mcp(after,'compare_images',old_items)
    expected=[r['comparison']['sha256'] for r in json.load(open(repo.parent/'responsive-ui-audit/proof.json'))['comparisons']]+[digest(r['salient']) for r in prior['cases']]
    assert [digest(x) for x in old]==expected
    a.out.write_text(json.dumps({'exact':receipt,'old_salient_sha256':expected,'old_salient_all_unchanged':True},indent=2)+'\n')
    print(len(rows),'exact installed cases and',len(old),'unchanged salient cases')
if __name__=='__main__':main()
