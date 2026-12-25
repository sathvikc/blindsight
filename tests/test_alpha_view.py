"""Alpha compositing is a visible-pixel contract, not a raw-RGB inspection."""
import numpy as np
from PIL import Image
import pytest
from blindsight import extract
from blindsight.context import load_context
from blindsight.modules import REGISTRY
from blindsight.mcp_server import _extract_from_source

@pytest.mark.parametrize('mode', ['RGBA','LA','P','RGB','L'])
def test_decoded_alpha_view_matches_integer_reference(tmp_path,mode):
    p=tmp_path/'source.png'
    if mode=='RGBA':
        im=Image.new('RGBA',(12,12),(200,40,10,128));im.putpixel((0,0),(255,0,0,0));im.save(p)
    elif mode=='LA':
        im=Image.new('LA',(12,12),(40,128));im.putpixel((0,0),(0,0));im.save(p)
    elif mode=='P':
        im=Image.new('P',(12,12),1);im.putpalette([255,0,0,0,0,255]+[0]*762);im.putpixel((0,0),0);im.save(p,transparency=bytes([0,128]))
    elif mode=='RGB':
        im=Image.new('RGB',(12,12),'blue');im.putpixel((0,0),(255,0,0));im.save(p,transparency=(255,0,0))
    else:
        im=Image.new('L',(12,12),40);im.putpixel((0,0),0);im.save(p,transparency=0)
    with Image.open(p) as im:
        a=np.asarray(im.convert('RGBA')).astype(np.uint32)
    alpha=a[:,:,3:4]
    ref=((a[:,:,:3]*alpha+255*(255-alpha)+127)//255).astype(np.uint8)
    ctx=load_context(str(p),composite_alpha=True)
    np.testing.assert_array_equal(np.asarray(ctx.visual_pil),ref)
    np.testing.assert_array_equal(ctx.rgb,ref)
    assert ctx.pil.mode==mode
    assert ctx.image_view['alpha_zero_pixels']==1
    assert ctx.image_view['alpha_partial_pixels']==(143 if mode in ('RGBA','LA','P') else 0)
    assert ctx.image_view['alpha_opaque_pixels']==(0 if mode in ('RGBA','LA','P') else 143)
    # Direct historical pairwise image loads do not silently gain a matte.
    old=load_context(str(p))
    assert old.image_view is None
    assert old.visual_pil is old.pil

def test_opaque_and_unused_transparency_metadata_no_notice(tmp_path):
    p=tmp_path/'rgba.png';Image.new('RGBA',(30,30),(20,30,40,255)).save(p)
    q=tmp_path/'palette.png';im=Image.new('P',(30,30),1);im.putpalette([10,20,30,20,30,40]+[0]*762);im.save(q,transparency=0)
    for source in (p,q):
        d=extract(str(source),modules=['stats','colors'])
        assert 'image_view' not in d.to_json()
        assert 'image view:' not in d.to_text()
        assert load_context(str(source),composite_alpha=True).visual_pil.mode in ('RGBA','P')

def test_hidden_rgb_metamorphic_all_visual_modules_and_budget(tmp_path):
    a=np.zeros((160,200,4),dtype=np.uint8)
    a[:,:,:3]=np.random.default_rng(321).integers(0,256,a[:,:,:3].shape,dtype=np.uint8)
    p=tmp_path/'hidden.png';Image.fromarray(a).save(p)
    q=tmp_path/'white.png';Image.new('RGB',(200,160),'white').save(q)
    modules=[m.NAME for m in REGISTRY if m.NAME!='exif']
    x=extract(str(p),modules=modules);y=extract(str(q),modules=modules)
    assert x.to_json()['modules']==y.to_json()['modules']
    d=extract(str(p),modules=['colors'])
    assert d.to_json()['image_view']==dict(alpha_composite='#ffffff',alpha_zero_pixels=32000,alpha_partial_pixels=0,alpha_opaque_pixels=0)
    assert 'image view: transparency composited on white' in d.to_text(max_chars=800)
    assert 'Other backgrounds may differ.' in d.to_text()
    
def test_first_apng_frame_and_raw_exif(tmp_path):
    p=tmp_path/'animated.png';im=Image.new('RGBA',(20,20),(0,0,0,0))
    exif=im.getexif();exif[274]=3
    im.save(p,save_all=True,append_images=[Image.new('RGBA',im.size,'red')],duration=100,loop=0,exif=exif)
    ctx=load_context(str(p),composite_alpha=True)
    assert ctx.pil.getexif()[274]==3
    assert ctx.visual_pil.getpixel((0,0))==(255,255,255)
    assert ctx.image_view['alpha_zero_pixels']==400

def test_mcp_transparent_palette_crop_preserves_key_and_crop_local_alpha_counts(tmp_path):
    p=tmp_path/'palette.png'
    im=Image.new('P',(80,40),1);im.putpalette([255,0,0,0,0,255]+[0]*762)
    im.paste(0,(0,0,40,40));im.save(p,transparency=bytes([0,255]))
    d=_extract_from_source(str(p),modules=['stats','colors'],crop=(0,0,.5,1))
    assert d.to_json()['image_view']['alpha_zero_pixels']==1600
    assert d.region['box_pixels']==[0,0,40,40]
    q=tmp_path/'white.png';Image.new('RGB',(40,40),'white').save(q)
    assert d.to_json()['modules']==extract(str(q),modules=['stats','colors']).to_json()['modules']
    opaque=_extract_from_source(str(p),modules=['stats'],crop=(.5,0,1,1))
    assert 'image_view' not in opaque.to_json()
