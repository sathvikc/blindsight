"""Exact same-coordinate RGB evidence and explicit refusal boundaries."""
from __future__ import annotations

import copy
import json
import struct
import zlib

import jsonschema
import numpy as np
from PIL import Image
import pytest

from blindsight import compare_pixel_changes, mcp_server
from blindsight import color_regions, pixel_changes
from blindsight.cli import main
from blindsight.mcp_schemas import OUTPUT_SCHEMAS


def save(tmp_path, im, name='a.png', **kwargs):
    p=tmp_path/name
    im.save(p, **kwargs)
    return p


def pair(tmp_path, size=(20, 15)):
    return save(tmp_path, Image.new('RGB', size, 'black')), save(tmp_path, Image.new('RGB', size, 'white'), 'b.png')


def call(args):
    return mcp_server.handle_message({'jsonrpc':'2.0','id':1,'method':'tools/call',
        'params':{'name':'compare_pixel_changes','arguments':args}})['result']


def schema(result):
    jsonschema.validate(result, OUTPUT_SCHEMAS['compare_pixel_changes'])


def test_exact_geometry_and_crop(tmp_path):
    arr=np.zeros((8,10,3),np.uint8);a=save(tmp_path,Image.fromarray(arr))
    arr[1,1,0]=1;arr[2,2,2]=1;arr[3,3,1]=1;arr[7,8:10]=255
    b=save(tmp_path,Image.fromarray(arr),'b.png')
    r=compare_pixel_changes(a,b);schema(r)
    assert r['status']=='compared' and r['changed_pixels']==5 and r['changed_fraction']==5/80
    assert r['regions']==[{'box_pixels':[1,1,4,4],'pixels':3,'bbox':[.1,.125,.4,.5]},
                          {'box_pixels':[8,7,10,8],'pixels':2,'bbox':[.8,.875,1,1]}]
    assert r['components']==2 and r['regions_complete'] and 'region' not in r
    assert compare_pixel_changes(b,a)==r
    local=compare_pixel_changes(a,b,crop=[.2,.25,.4,.5]);schema(local)
    assert local['first_size']==local['second_size']==[10,8]
    assert local['image_size']==[2,2] and local['changed_pixels']==2 and local['changed_fraction']==.5
    assert local['region']=={'original_width':10,'original_height':8,'box_pixels':[2,2,4,4]}
    assert local['coordinate_frame']=='crop-local-decoded-image-pixel-edges'
    assert local['regions']==[{'box_pixels':[0,0,2,2],'pixels':2,'bbox':[0,0,1,1]}]
    one=compare_pixel_changes(a,b,crop=[.1,.125,.2,.25]);schema(one)
    assert one['image_size']==[1,1] and one['changed_fraction']==1
    zero=compare_pixel_changes(a,a,crop=[0,0,.1,.125]);schema(zero)
    assert zero['status']=='compared' and zero['changed_pixels']==zero['components']==0 and zero['regions']==[]


def test_component_cap_exact(tmp_path):
    a=np.zeros((30,30,3),np.uint8);p=save(tmp_path,Image.fromarray(a))
    coords=[(y,x) for y in range(0,30,2) for x in range(0,30,2)]
    for y,x in coords[:128]:a[y,x]=255
    b=save(tmp_path,Image.fromarray(a),'b.png');r=compare_pixel_changes(p,b)
    assert r['status']=='compared' and len(r['regions'])==128;schema(r)
    y,x=coords[128];a[y,x]=255;b=save(tmp_path,Image.fromarray(a),'b.png')
    r=compare_pixel_changes(p,b);schema(r)
    assert r['status']=='component_cap' and r['reason']=='too_many_components'
    assert r['changed_pixels']==r['components']==129 and r['regions']==[] and not r['regions_complete']


@pytest.mark.parametrize('mode,kwargs,name', [('RGB',{},'b.png'),('RGBA',{},'b.png'),
    ('L',{},'b.png'),('LA',{},'b.png'),('1',{},'b.png'),('P',{'bits':1},'b.png'),
    ('P',{},'b.gif'),('RGB',{'lossless':True},'b.webp'),('RGB',{},'b.jpg'),('L',{},'b.jpg')])
def test_opaque_decoded_equivalence(tmp_path,mode,kwargs,name):
    im=Image.new(mode,(4,6),255 if mode in ('L','1','P') else (255,255) if mode=='LA' else (255,255,255,255) if mode=='RGBA' else (255,255,255))
    if mode=='P':
        im=Image.new('P',(4,6),1);im.putpalette([0,0,0,255,255,255]+[0]*762)
    a=save(tmp_path,Image.new('RGB',(4,6),'white'));b=save(tmp_path,im,name,**kwargs)
    r=compare_pixel_changes(a,b);schema(r)
    assert r['status']=='compared' and r['changed_pixels']==0


def test_palette_index_not_pixel_equality(tmp_path):
    im=Image.new('P',(4,4),0);im.putpalette([1,2,3,1,2,3]+[0]*762);a=save(tmp_path,im)
    b=save(tmp_path,Image.fromarray(np.ones((4,4),np.uint8),'P'),'b.png')
    im.paste(1,(0,0,4,4));im.save(b)
    assert compare_pixel_changes(a,b)['changed_pixels']==0


def png_raw(tmp_path,depth,color_type,raw,name='raw.png',pre=(),post=()):
    def chunk(t,data):return struct.pack('>I',len(data))+t+data+struct.pack('>I',zlib.crc32(t+data)&0xffffffff)
    p=tmp_path/name
    p.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',2,1,depth,color_type,0,0,0))+
                  b''.join(chunk(t,d) for t,d in pre)+chunk(b'IDAT',zlib.compress(b'\0'+raw))+
                  b''.join(chunk(t,d) for t,d in post)+chunk(b'IEND',b''))
    return p


@pytest.mark.parametrize('color_type,channels',[(0,1),(2,3),(4,2),(6,4)])
def test_raw_png16_rejects_before_pixel_decode(tmp_path,monkeypatch,color_type,channels):
    a=save(tmp_path,Image.new('RGB',(2,1),'black'))
    b=png_raw(tmp_path,16,color_type,b'\0\x01'*channels*2)
    monkeypatch.setattr(pixel_changes,'load_measured_source',lambda *a,**k:pytest.fail('high-depth decoded'))
    r=compare_pixel_changes(a,b);schema(r)
    assert r['status']=='abstain' and r['reason']=='unsupported_sample_depth' and r['reason_source']=='second'
    assert r['changed_pixels'] is None and r['image_size'] is None


@pytest.mark.parametrize('depth,raw,value',[(1,b'\x80',255),(2,b'\x40',85),(4,b'\x10',17)])
def test_low_bit_grayscale_lossless_expansion(tmp_path,depth,raw,value):
    a=png_raw(tmp_path,depth,0,raw)
    b=save(tmp_path,Image.fromarray(np.array([[value,0]],np.uint8)),'b.png')
    assert compare_pixel_changes(a,b)['changed_pixels']==0


def test_alpha_and_keyed_sources(tmp_path):
    a,b=pair(tmp_path,(2,1))
    rgba=save(tmp_path,Image.new('RGBA',(2,1),(0,0,0,255)),'opaque.png')
    assert compare_pixel_changes(a,rgba)['changed_pixels']==0
    for alpha in (0,128):
        p=save(tmp_path,Image.new('RGBA',(2,1),(0,0,0,alpha)),'alpha.png')
        r=compare_pixel_changes(p,rgba);schema(r)
        assert r['reason']=='nonopaque_image' and r['reason_source']=='first' and r['changed_pixels'] is None
    im=Image.new('P',(2,1),1);im.putpalette([255,0,0,0,0,0]+[0]*762)
    p=save(tmp_path,im,'key.png',transparency=0);assert compare_pixel_changes(p,a)['changed_pixels']==0
    im.putpixel((1,0),0);im.save(p,transparency=0)
    assert compare_pixel_changes(a,p,crop=[0,0,.5,1])['reason']=='nonopaque_image'
    # Raw low-bit key 1 expands to 85. Its visible sample is transparent.
    low=png_raw(tmp_path,2,0,b'\x40',pre=[(b'tRNS',b'\0\1')])
    assert compare_pixel_changes(a,low)['reason']=='nonopaque_image'
    malformed=png_raw(tmp_path,8,0,b'\0\xff',post=[(b'tRNS',b'\0\0')])
    with pytest.raises(ValueError,match='transparency key'):
        compare_pixel_changes(a,malformed)


@pytest.mark.parametrize('name,mode,reason', [('a.bmp','RGB','unsupported_format'),('a.tiff','RGB','unsupported_format'),
    ('a.jpg','CMYK','unsupported_mode')])
def test_unsupported_format_mode(tmp_path,name,mode,reason):
    a,b=pair(tmp_path,(4,4));p=save(tmp_path,Image.new(mode,(4,4)),name)
    r=compare_pixel_changes(a,p);schema(r);assert r['reason']==reason and r['reason_source']=='second'


@pytest.mark.parametrize('name',['anim.gif','anim.png','anim.webp'])
def test_animation_refused(tmp_path,name):
    a,b=pair(tmp_path,(4,4));p=save(tmp_path,Image.new('RGB',(4,4),'red'),name,save_all=True,append_images=[Image.new('RGB',(4,4),'blue')],duration=50)
    r=compare_pixel_changes(a,p);schema(r);assert r['reason']=='animated_image' and r['reason_source']=='second'


def test_original_caps_and_early_geometry(tmp_path,monkeypatch):
    a,b=pair(tmp_path,(4,4));different=save(tmp_path,Image.new('RGB',(3,4)),'different.png')
    for size in ((4097,1),(2001,2000)):
        p=save(tmp_path,Image.new('RGB',size),'big.png');r=compare_pixel_changes(a,p,crop=[0,0,.25,.25]);schema(r)
        assert r['reason']=='input_cap' and r['reason_source']=='second'
    huge=tmp_path/'large.bin'
    with huge.open('wb') as f:f.truncate(32*1024*1024+1)
    old_open=Image.open
    with monkeypatch.context() as m:
        m.setattr(Image,'open',lambda *a,**k:pytest.fail('byte cap opened source'))
        r=compare_pixel_changes(a,huge);schema(r);assert r['reason']=='source_bytes_cap' and r['first_size'] is None
    monkeypatch.setattr(pixel_changes,'load_measured_source',lambda *a,**k:pytest.fail('invalid geometry decoded'))
    r=compare_pixel_changes(a,different);schema(r);assert r['reason']=='different_dimensions' and 'reason_source' not in r
    with pytest.raises(ValueError,match='smaller than 1x1'):compare_pixel_changes(a,b,crop=[0,0,.001,.001])


@pytest.mark.parametrize('crop',[[0,0,0,1],[False,0,1,1],[0,0,float('nan'),1],[],[0,0,1,2]])
def test_invalid_options_before_path(crop):
    class Unread:
        def __fspath__(self):pytest.fail('invalid crop reached path')
    with pytest.raises(ValueError):compare_pixel_changes(Unread(),Unread(),crop=crop)


def test_missing_directory_stricter_pillow_and_decoder(tmp_path,monkeypatch):
    a,b=pair(tmp_path,(4,4))
    with pytest.raises(FileNotFoundError):compare_pixel_changes(a,tmp_path/'missing')
    with pytest.raises(ValueError,match='regular local'):compare_pixel_changes(a,tmp_path)
    p=tmp_path/'broken.png';p.write_bytes(a.read_bytes()[:30])
    with pytest.raises((OSError,ValueError)):compare_pixel_changes(a,p)
    monkeypatch.setattr(Image,'MAX_IMAGE_PIXELS',10)
    with pytest.warns(Image.DecompressionBombWarning),pytest.raises(ValueError,match='exceeds 10 pixels'):
        compare_pixel_changes(a,b)


def test_defensive_source_outcomes(tmp_path,monkeypatch):
    a,b=pair(tmp_path,(4,4));real=pixel_changes.load_measured_source
    with monkeypatch.context() as m:
        m.setattr(pixel_changes,'load_measured_source',lambda *a,**k:(None,None,{}))
        assert compare_pixel_changes(a,b)['reason']=='animated_image'
    for expected in ('decoded_size_changed','unsupported_mode'):
        class Dummy:
            size=(123,456) if expected=='decoded_size_changed' else (4,4)
            mode='CMYK'
        monkeypatch.setattr(pixel_changes,'load_measured_source',lambda *a,**k:(None,None,None))
        assert pixel_changes._opaque_rgb(Dummy(),(4,4))==(None,expected)
    monkeypatch.setattr(pixel_changes,'load_measured_source',real)
    class OddJPEG:
        format='JPEG';size=(4,4);mode='RGB';bits=12;is_animated=False
    assert pixel_changes._header_reason(OddJPEG())=='unsupported_sample_depth'
    monkeypatch.setattr(color_regions,'cv2',None)
    with pytest.raises(RuntimeError,match='OpenCV'):compare_pixel_changes(a,b)


def test_cli_and_mcp_strict_options_and_text(tmp_path,capsys):
    a,b=pair(tmp_path,(4,4));args=[str(a),'--compare-pixels-to',str(b)]
    expected=compare_pixel_changes(a,b,crop=[0,0,.5,.5])
    assert main(args+['--crop','0','0','.5','.5','-f','json'])==0
    assert json.loads(capsys.readouterr().out)==expected
    assert main(args)==0 and '16 changed pixels' in capsys.readouterr().out
    assert 'Original pixel crop' in pixel_changes.render_pixel_changes(expected)
    cap={**expected,'status':'component_cap','regions_complete':False,'regions':[]};assert 'Component cap' in pixel_changes.render_pixel_changes(cap)
    raw={'first':str(a),'second':str(b),'crop':[0,0,.5,.5],'format':'json'}
    result=call(raw);assert not result['isError'] and json.loads(result['content'][0]['text'])==expected
    text=call({'first':str(a),'second':str(b)});assert 'EXACT PIXEL CHANGES' in text['content'][0]['text']
    different=save(tmp_path,Image.new('RGB',(1,1)),'other.png');d=compare_pixel_changes(a,different)
    assert 'Not measured: different_dimensions' in pixel_changes.render_pixel_changes(d)
    d=compare_pixel_changes(a,save(tmp_path,Image.new('RGBA',(4,4)),'alpha.png'))
    assert '(second image)' in pixel_changes.render_pixel_changes(d)
    for options in (['--modules','stats'],['--frame-index','1'],['--coordinate-frame','display'],['--color-mode','icc-srgb'],['--color-tolerance','1'],['--map-direction','query_to_reference']):
        assert main(args+options)==2;capsys.readouterr()
    with pytest.raises(SystemExit) as e:main(args+['--compare-pixels-to',str(b)])
    assert e.value.code==2;capsys.readouterr()
    assert main([str(a),'--compare-pixels-to',str(tmp_path/'missing')])==1;assert 'could not compare pixels' in capsys.readouterr().err
    for invalid in ({'format':'bad'},{'crop':None},{'first':123},{'page_index':0},{'frame_index':0},{'tolerance':0}):
        assert call({**raw,**invalid})['isError']


def test_schema_rejects_false_zero_and_extra_fields(tmp_path):
    a,b=pair(tmp_path,(4,4));r=compare_pixel_changes(a,b);schema(r)
    for bad in ({**r,'invented':True},{**r,'status':'abstain'},{**r,'changed_pixels':0},{**r,'reason':'guessed'},{**r,'coordinate_frame':'crop-local-decoded-image-pixel-edges'}):
        with pytest.raises(jsonschema.ValidationError):schema(bad)
    different=save(tmp_path,Image.new('RGB',(1,1)),'other.png');d=compare_pixel_changes(a,different)
    with pytest.raises(jsonschema.ValidationError):schema({**d,'changed_pixels':0})


def test_png_sample_fields_require_original_header(tmp_path):
    import io
    from types import SimpleNamespace
    from blindsight.context import png_sample_fields
    p=save(tmp_path,Image.new('RGB',(2,1)))
    with Image.open(p) as im:
        im.load()
        with pytest.raises(ValueError,match='sample depth encoding unavailable'):
            png_sample_fields(im,purpose='sample depth')
    for raw in (b'short', b'\0'*29):
        stream=io.BytesIO(raw);stream.seek(2)
        with pytest.raises(ValueError,match='invalid PNG header for sample depth decoding'):
            png_sample_fields(SimpleNamespace(fp=stream),purpose='sample depth')
        assert stream.tell()==2


def test_gray16_exact_precision_and_transport(tmp_path, capsys):
    source = np.array([[32768, 0, 65535], [257, 128, 129]], np.uint16)
    a = save(tmp_path, Image.fromarray(source))
    changed = source.copy()
    changed[0, 0] += 1
    changed[1, 1] -= 1
    b = save(tmp_path, Image.fromarray(changed), 'b.png')
    assert compare_pixel_changes(a, b)['reason'] == 'unsupported_sample_depth'
    assert compare_pixel_changes(a, b, sample_mode='rgb8') == compare_pixel_changes(a,b)
    r = compare_pixel_changes(a, b, sample_mode="gray16")
    schema(r)
    assert r['method'] == 'same_coordinate_decoded_gray16'
    assert r['color_space'] == 'decoded-gray16'
    assert r['changed_pixels'] == 2 and r['components'] == 1
    assert r['regions'][0]['box_pixels'] == [0, 0, 2, 2]
    assert compare_pixel_changes(b, a, sample_mode="gray16") == r
    zero = compare_pixel_changes(a, a, sample_mode="gray16")
    schema(zero)
    assert zero['changed_pixels'] == 0
    crop = [0, 0, 1/3, .5]
    local = compare_pixel_changes(a, b, sample_mode="gray16", crop=crop)
    schema(local)
    assert local['changed_pixels'] == 1 and local['image_size'] == [1, 1]
    assert main([str(a), '--compare-pixels-to', str(b), '--pixel-sample-mode', 'gray16',
                 '--crop', *map(str,crop), '-f','json']) == 0
    assert json.loads(capsys.readouterr().out) == local
    result=call({'first':str(a),'second':str(b),'format':'json','sample_mode':'gray16','crop':crop})
    assert not result['isError'] and json.loads(result['content'][0]['text'])==local
    text=call({'first':str(a),'second':str(b),'sample_mode':'gray16'})
    assert 'grayscale PNG16 sample' in text['content'][0]['text']
    for args in ([], ['--measure-color','#ffffff'], ['--compare-to',str(b)], ['--overlap-with',str(b)], ['--locate-in',str(b)], ['--measure-colors','[]']):
        assert main([str(a),'--pixel-sample-mode','gray16',*args])==2
        assert 'requires --compare-pixels-to' in capsys.readouterr().err
    result=call({'first':str(a),'second':str(b),'sample_mode':'bad'})
    assert result['isError']
    invalid=copy.deepcopy(r);invalid['color_space']='decoded-rgb8'
    with pytest.raises(jsonschema.ValidationError):schema(invalid)


@pytest.mark.parametrize("depth,mode,channels", [(8,0,1),(16,2,3),(16,4,2),(16,6,4)])
def test_gray16_source_mismatch(tmp_path,monkeypatch,depth,mode,channels):
    a=png_raw(tmp_path,16,0,b'\x00\x01'*2,name='first.png')
    b=png_raw(tmp_path,depth,mode,b'\0'*(2*channels*(depth//8)))
    monkeypatch.setattr(pixel_changes,'load_measured_source',lambda *a,**k:pytest.fail('unsupported source decoded'))
    r=compare_pixel_changes(a,b,sample_mode="gray16")
    schema(r)
    assert r['reason']=='unsupported_sample_depth' and r['reason_source']=='second'
    assert r['changed_pixels'] is None
    assert compare_pixel_changes(b,a,sample_mode="gray16")['reason_source']=='first'


def test_gray16_keyed_animated_and_format(tmp_path):
    a=save(tmp_path,Image.fromarray(np.zeros((1,2),np.uint16)))
    b=png_raw(tmp_path,16,0,b'\0\x01'*2,pre=[(b'tRNS',b'\0\1')])
    with pytest.raises(ValueError,match='16-bit PNG transparency'):compare_pixel_changes(a,b,sample_mode='gray16')
    b=png_raw(tmp_path,16,0,b'\0\x01'*2,post=[(b'tRNS',b'\0\1')])
    with pytest.raises(ValueError,match='transparency key'):compare_pixel_changes(a,b,sample_mode='gray16')
    other=save(tmp_path,Image.new('RGB',(2,1)),'other.jpg')
    assert compare_pixel_changes(a,other,sample_mode='gray16')['reason']=='unsupported_format'
    other=save(tmp_path,Image.fromarray(np.zeros((1,2),np.uint16)),'other.tiff')
    assert compare_pixel_changes(a,other,sample_mode='gray16')['reason']=='unsupported_format'
    p=save(tmp_path,Image.new('RGB',(2,1)), 'animated.png', save_all=True,
           append_images=[Image.new('RGB',(2,1),'red')],duration=50)
    assert compare_pixel_changes(a,p,sample_mode='gray16')['reason']=='animated_image'


def test_gray16_defensive_and_preflight(tmp_path, monkeypatch):
    a=save(tmp_path,Image.fromarray(np.zeros((2,3),np.uint16)))
    b=save(tmp_path,Image.fromarray(np.zeros((2,2),np.uint16)), 'b.png')
    class Unread:
        def __fspath__(self):pytest.fail('invalid mode reached path')
    for option in (None, [], True, 'unknown'):
        with pytest.raises(ValueError,match='sample_mode'):compare_pixel_changes(Unread(),Unread(),sample_mode=option)
    with monkeypatch.context() as m:
        m.setattr(pixel_changes,'load_measured_source',lambda *a,**k:pytest.fail('different dimensions decoded'))
        assert compare_pixel_changes(a,b,sample_mode='gray16')['reason']=='different_dimensions'
    for mode,size,alpha,frame,expected in [('RGB',(3,2),False,None,'unsupported_mode'),
                                          ('I',(2,2),False,None,'decoded_size_changed'),
                                          ('I',(3,2),True,None,'nonopaque_image'),
                                          ('I',(3,2),False,{},'animated_image')]:
        class Dummy:
            pass
        im=Dummy();im.mode=mode;im.size=size
        monkeypatch.setattr(pixel_changes,'has_alpha_data',lambda _ : alpha)
        monkeypatch.setattr(pixel_changes,'load_measured_source',lambda *a,**k:(None,None,frame))
        assert pixel_changes._opaque_gray16(im,(3,2))==(None,expected)
    class OddPNG:
        format='PNG';size=(3,2);mode='RGB';is_animated=False;default_image=False
    monkeypatch.setattr(pixel_changes,'png_sample_fields',lambda *a,**k:(16,0))
    assert pixel_changes._header_reason(OddPNG(),"gray16")=="unsupported_mode"


def test_gray16_legacy_signed_decoder_exact_values():
    # Older Pillow versions retain unsigned PNG16 codes in a signed I raster.
    # Exercise that valid representation directly on the reference build too.
    values = np.array([[0, 32769, 65535]], dtype=np.int32)
    image = Image.fromarray(values)
    assert image.mode == 'I'
    retained = pixel_changes.gray16_samples(image)
    np.testing.assert_array_equal(retained, values)
    for invalid in (-1, 65536):
        image = Image.fromarray(np.array([[invalid]], dtype=np.int32))
        with pytest.raises(ValueError, match='invalid decoded unsigned'):
            pixel_changes.gray16_samples(image)


def _encoded_gray16(samples, interlace=0, filter_code=0):
    """Independent literal PNG encoder used for malformed and Adam7 fixtures."""
    def chunk(tag, data, corrupt=False):
        return (struct.pack('>I',len(data))+tag+data+
                struct.pack('>I',(zlib.crc32(tag+data)+int(corrupt))&0xffffffff))
    h,w=samples.shape
    header=chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,16,0,0,0,interlace))
    scans=[]
    if interlace:
        for x,y,dx,dy in ((0,0,8,8),(4,0,8,8),(0,4,4,8),(2,0,4,4),
                          (0,2,2,4),(1,0,2,2),(0,1,1,2)):
            for row in samples[y::dy,x::dx]:
                if len(row):
                    scans.append(bytes([filter_code])+row.astype('>u2').tobytes())
    else:
        scans=[bytes([filter_code])+row.astype('>u2').tobytes() for row in samples]
    return b'\x89PNG\r\n\x1a\n'+header, zlib.compress(b''.join(scans)), chunk


@pytest.mark.parametrize("shape",[(1,1),(1,7),(7,1),(7,13),(16,16)])
def test_gray16_independent_adam7_and_multi_idat(tmp_path,shape):
    original=(np.arange(np.prod(shape),dtype=np.uint16)*257+1).reshape(shape)
    plain=save(tmp_path,Image.fromarray(original))
    h,d,ch=_encoded_gray16(original,interlace=1)
    p=tmp_path/'adam7.png'
    p.write_bytes(h+ch(b'qXYZ',b'unknown ancillary')+ch(b'IDAT',d[:3])+
                  ch(b'IDAT',b'')+ch(b'IDAT',d[3:])+ch(b'qXYZ',b'after IDAT')+ch(b'IEND',b''))
    r=compare_pixel_changes(plain,p,sample_mode='gray16');schema(r)
    assert r['changed_pixels']==0
    changed=original.copy();changed[-1,-1]+=1
    changed_path=save(tmp_path,Image.fromarray(changed),'changed.png')
    assert compare_pixel_changes(changed_path,p,sample_mode='gray16')['regions'][0]['box_pixels']==[
        shape[1]-1,shape[0]-1,shape[1],shape[0]]


@pytest.mark.parametrize("case", [
    "idat_crc","iend_crc","missing_iend","nonempty_iend","trailing_iend",
    "unknown_critical","duplicate_ihdr","gap_idat","bad_chunk_name","late_key",
    "missing_adler","extra_scanline","extra_compressed","invalid_zlib","bad_filter",
    "late_animation","missing_idat",
])
def test_gray16_malformed_container_and_compressed_data(tmp_path,case):
    samples=np.array([[0x1234,0x5678]],dtype=np.uint16)
    h,d,ch=_encoded_gray16(samples)
    i=ch(b'IDAT',d);e=ch(b'IEND',b'')
    valid=tmp_path/'valid.png';valid.write_bytes(h+i+e)
    raw=b'\0'+samples.astype('>u2').tobytes()
    malformed={
        'idat_crc':h+ch(b'IDAT',d,True)+e,
        'iend_crc':h+i+ch(b'IEND',b'',True),
        'missing_iend':h+i,
        'nonempty_iend':h+i+ch(b'IEND',b'x'),
        'trailing_iend':h+i+e+b'junk',
        'unknown_critical':h+i+ch(b'QXYZ',b'x')+e,
        'duplicate_ihdr':h+i+h[8:]+e,
        'gap_idat':h+ch(b'IDAT',d[:3])+ch(b'qXYZ',b'x')+ch(b'IDAT',d[3:])+e,
        'bad_chunk_name':h+i+ch(b'qXyZ',b'x')+e,
        'late_key':h+i+ch(b'tRNS',b'\0\0')+e,
        'missing_adler':h+ch(b'IDAT',d[:-4])+e,
        'extra_scanline':h+ch(b'IDAT',zlib.compress(raw+b'\0\xfe\xff'))+e,
        'extra_compressed':h+ch(b'IDAT',d+b'junk')+e,
        'invalid_zlib':h+ch(b'IDAT',b'not-zlib')+e,
        'bad_filter':h+ch(b'IDAT',zlib.compress(b'\x05'+raw[1:]))+e,
        'late_animation':h+i+ch(b'acTL',struct.pack('>II',1,0))+e,
        'missing_idat':h+e,
    }[case]
    p=tmp_path/'bad.png';p.write_bytes(malformed)
    with pytest.raises((ValueError,OSError,SyntaxError)):
        compare_pixel_changes(valid,p,sample_mode='gray16')


def test_gray16_opened_source_changed_or_grown(tmp_path,monkeypatch):
    from io import BytesIO
    h,d,ch=_encoded_gray16(np.array([[1,2]],np.uint16));tail=ch(b'IDAT',d)+ch(b'IEND',b'')
    raw=h+tail
    # Validate the actual open stream, not merely the path stat or previously
    # decoded header. A file can change between preflight and strict validation.
    with Image.open(BytesIO(raw)) as im:
        im.fp.seek(0);im.fp.write(b'X')
        with pytest.raises(ValueError,match='IHDR or CRC'):
            pixel_changes._validate_gray16_png(im)
    with Image.open(BytesIO(raw)) as im:
        other_h,_,_=_encoded_gray16(np.array([[1,2,3]],np.uint16))
        im.fp.seek(0);im.fp.write(other_h)
        with pytest.raises(ValueError,match='unsupported IHDR'):
            pixel_changes._validate_gray16_png(im)
    with Image.open(BytesIO(raw)) as im:
        monkeypatch.setattr(color_regions,'_MAX_SOURCE_BYTES',len(raw)+1)
        im.fp.seek(0,2);im.fp.write(b'xx')
        with pytest.raises(ValueError,match='source byte cap'):
            pixel_changes._validate_gray16_png(im)


@pytest.mark.parametrize("tolerance",[0,1,2,8,16,254])
def test_channel_tolerance_native_exact_boundary_and_crop(tmp_path,tolerance):
    a=np.array([[[255,0,0],[0,0,255],[7,7,7],[0,0,0]],
                [[255,255,255],[1,2,3],[100,110,120],[255,255,0]],
                [[0,0,0],[255,0,255],[5,6,7],[0,0,0]]],dtype=np.uint8)
    b=np.array([[[0,0,0],[0,0,254],[7,7,9],[0,0,0]],
                [[254,253,247],[17,2,3],[100,110,120],[0,255,0]],
                [[0,0,0],[255,1,255],[7,8,9],[0,0,0]]],dtype=np.uint8)
    p=save(tmp_path,Image.fromarray(a));q=save(tmp_path,Image.fromarray(b),'b.png')
    delta=np.abs(a.astype(np.int16)-b.astype(np.int16)).max(axis=2)
    for crop,mask in ((None,delta>tolerance),([.25,0,1,1],delta[:,1:]>tolerance)):
        r=compare_pixel_changes(p,q,crop=crop,channel_tolerance=tolerance);schema(r)
        assert r["channel_tolerance"]==tolerance
        assert r["method"]==("same_coordinate_decoded_rgb8_threshold" if tolerance else "same_coordinate_decoded_rgb8")
        assert r["changed_pixels"]==int(mask.sum()) and r["changed_fraction"]==mask.mean()
        assert compare_pixel_changes(q,p,crop=crop,channel_tolerance=tolerance)==r
        if crop is not None:assert r["region"]["box_pixels"]==[1,0,4,3]
        if tolerance==0:
            old=compare_pixel_changes(p,q,crop=crop)
            assert {k:v for k,v in r.items() if k!="channel_tolerance"}==old
            assert "channel_tolerance" not in old
    r=compare_pixel_changes(p,p,channel_tolerance=tolerance);schema(r)
    assert r["changed_pixels"]==0 and r["regions"]==[]


def test_channel_tolerance_can_increase_components_and_cap(tmp_path):
    a=np.zeros((30,30,3),np.uint8);b=np.full_like(a,1)
    coords=[(y,x) for y in range(0,30,2) for x in range(0,30,2)]
    for y,x in coords[:128]:b[y,x]=255
    p=save(tmp_path,Image.fromarray(a));q=save(tmp_path,Image.fromarray(b),'b.png')
    assert compare_pixel_changes(p,q)["components"]==1
    r=compare_pixel_changes(p,q,channel_tolerance=1);schema(r)
    assert r["status"]=="compared" and r["changed_pixels"]==r["components"]==128
    y,x=coords[128];b[y,x]=255;save(tmp_path,Image.fromarray(b),'b.png')
    r=compare_pixel_changes(p,q,channel_tolerance=1);schema(r)
    assert r["status"]=="component_cap" and r["changed_pixels"]==r["components"]==129
    assert r["regions"]==[] and not r["regions_complete"]
    assert "Component cap" in pixel_changes.render_pixel_changes(r)


@pytest.mark.parametrize("shape",[(1,1),(1,7),(7,1)])
def test_channel_tolerance_tiny_opaque_and_nonopaque(tmp_path,shape):
    a=np.full((*shape,4),255,np.uint8);b=a.copy();b[...,2]=253
    p=save(tmp_path,Image.fromarray(a));q=save(tmp_path,Image.fromarray(b),'b.png')
    one=compare_pixel_changes(p,q,channel_tolerance=1);schema(one)
    assert one["changed_pixels"]==np.prod(shape)
    none=compare_pixel_changes(p,q,channel_tolerance=2);schema(none)
    assert none["changed_pixels"]==0
    b[...,3]=254;save(tmp_path,Image.fromarray(b),'b.png')
    r=compare_pixel_changes(p,q,channel_tolerance=16);schema(r)
    assert r["status"]=="abstain" and r["reason"]=="nonopaque_image" and r["channel_tolerance"]==16
    assert r["changed_pixels"] is None and r["reason_source"]=="second"


def test_channel_tolerance_refusal_provenance_and_unsupported_gray16(tmp_path,monkeypatch):
    a,b=pair(tmp_path);q=save(tmp_path,Image.new("RGB",(1,1)),"diff.png")
    for second,reason in ((q,"different_dimensions"),(save(tmp_path,Image.new("CMYK",(20,15)),"c.jpg"),"unsupported_mode")):
        r=compare_pixel_changes(a,second,channel_tolerance=16);schema(r)
        assert r["method"]=="same_coordinate_decoded_rgb8_threshold"
        assert r["channel_tolerance"]==16 and r["status"]=="abstain" and r["reason"]==reason
        assert r["changed_pixels"] is None and "Not measured" in pixel_changes.render_pixel_changes(r)
    monkeypatch.setattr(color_regions,"_MAX_PIXELS",1)
    r=compare_pixel_changes(a,b,channel_tolerance=0);schema(r)
    assert r["reason"]=="input_cap" and r["channel_tolerance"]==0


def test_channel_tolerance_invalid_before_source_io(monkeypatch):
    def io(*args,**kwargs):pytest.fail("invalid option reached source I/O")
    monkeypatch.setattr(color_regions,"_native_path",io)
    for invalid in (-1,255,256,True,False,1.0,"1",[],{}):
        with pytest.raises(ValueError,match="channel_tolerance"):
            compare_pixel_changes("not-open","not-open",channel_tolerance=invalid)
        r=call({"first":"not-open","second":"not-open","channel_tolerance":invalid,"format":"json"})
        assert r["isError"] and "channel_tolerance" in r["content"][0]["text"]
    for t in (0,16):
        with pytest.raises(ValueError,match="only in rgb8"):
            compare_pixel_changes("not-open","not-open",sample_mode="gray16",channel_tolerance=t)
        r=call({"first":"not-open","second":"not-open","sample_mode":"gray16","channel_tolerance":t})
        assert r["isError"] and "rgb8" in r["content"][0]["text"]
    assert call({"first":"not-open","second":"not-open","channel_tolerance":None})["isError"]
    for flags in (["--pixel-channel-tolerance","1"],["--compare-pixels-to","not-open","--pixel-channel-tolerance","1","--pixel-channel-tolerance","2"],["--compare-pixels-to","not-open","--pixel-channel-tolerance","-1"],["--compare-pixels-to","not-open","--pixel-channel-tolerance","255"],["--compare-pixels-to","not-open","--pixel-channel-tolerance","0","--pixel-sample-mode","gray16"]):
        with pytest.raises(SystemExit) as e:main(["not-open",*flags])
        assert e.value.code==2
    for name in ("describe_image","read_text","compare_images","measure_color_regions"):
        r=mcp_server.handle_message({"jsonrpc":"2.0","id":4,"method":"tools/call",
             "params":{"name":name,"arguments":{"source":"not-open","channel_tolerance":1}}})["result"]
        assert r["isError"] and "only by compare_pixel_changes" in r["content"][0]["text"]


def test_channel_tolerance_cli_mcp_and_schema(tmp_path,capsys):
    a,b=pair(tmp_path,(4,4));args=[str(a),"--compare-pixels-to",str(b)]
    raw={"first":str(a),"second":str(b),"format":"json","crop":[0,0,.5,.5]}
    for t in (0,1,16,254):
        expected=compare_pixel_changes(a,b,crop=raw["crop"],channel_tolerance=t);schema(expected)
        assert main(args+["--pixel-channel-tolerance",str(t),"--crop","0","0",".5",".5","-f","json"])==0
        assert json.loads(capsys.readouterr().out)==expected
        got=call({**raw,"channel_tolerance":t})
        assert not got["isError"] and json.loads(got["content"][0]["text"])==expected
        text=call({"first":str(a),"second":str(b),"channel_tolerance":t})
        assert f"Channel tolerance {t}" in text["content"][0]["text"]
        if t:assert "zero does not establish equality" in text["content"][0]["text"]
    r=compare_pixel_changes(a,b,channel_tolerance=16)
    for bad in ({**r,"channel_tolerance":0},{**r,"channel_tolerance":255},
                {k:v for k,v in r.items() if k!="channel_tolerance"},
                {**r,"method":"same_coordinate_decoded_rgb8"},
                {**r,"method":"same_coordinate_decoded_gray16","color_space":"decoded-gray16","channel_tolerance":0}):
        with pytest.raises(jsonschema.ValidationError):schema(bad)
    tool_list=mcp_server.handle_message({"jsonrpc":"2.0","id":5,"method":"tools/list"})["result"]["tools"]
    input_schema=next(t["inputSchema"] for t in tool_list if t["name"]=="compare_pixel_changes")
    jsonschema.validate({**raw,"channel_tolerance":0},input_schema)
    for invalid in ({**raw,"sample_mode":"gray16","channel_tolerance":0},{**raw,"channel_tolerance":255},{**raw,"channel_tolerance":None}):
        with pytest.raises(jsonschema.ValidationError):jsonschema.validate(invalid,input_schema)


def _large_crop(size,box):
    w,h=size
    return [box[0]/w,box[1]/h,box[2]/w,box[3]/h]


@pytest.mark.parametrize("fmt",["png","jpg"])
def test_large_native_rgb8_crop_exact_with_tolerance_and_provenance(tmp_path,fmt):
    size=(3840,2160);box=[3000,2000,3008,2008]
    a=Image.new("RGB",size,(10,20,30));b=a.copy()
    b.paste((10,22,30),(3000,2000,3003,2003))
    b.paste((255,20,30),(3006,2006,3008,2008))
    p=save(tmp_path,a,'a.'+fmt);q=save(tmp_path,b,'b.'+fmt)
    with Image.open(p) as im:before=np.asarray(im.crop(box).convert("RGB"))
    with Image.open(q) as im:after=np.asarray(im.crop(box).convert("RGB"))
    delta=np.abs(before.astype(np.int16)-after.astype(np.int16)).max(axis=2)
    for t in (None,0,2,16,254):
        r=compare_pixel_changes(p,q,crop=_large_crop(size,box),channel_tolerance=t);schema(r)
        assert r["first_size"]==r["second_size"]==list(size)
        assert r["coordinate_frame"]=="crop-local-decoded-image-pixel-edges"
        assert r["region"]=={"original_width":3840,"original_height":2160,"box_pixels":box}
        assert r["image_size"]==[8,8] and r["changed_pixels"]==int((delta>(t or 0)).sum())
        assert r["changed_fraction"]==r["changed_pixels"]/64
        assert ("channel_tolerance" in r)==(t is not None)
        assert compare_pixel_changes(q,p,crop=_large_crop(size,box),channel_tolerance=t)==r
    old=compare_pixel_changes(p,q);schema(old)
    assert old["reason"]=="input_cap" and old["changed_pixels"] is None


def test_large_native_crop_actual_exact_source_and_roi_limits(tmp_path,monkeypatch):
    from PIL import ImageFile
    size=(4000,2250)
    p=save(tmp_path,Image.new("RGB",size,(1,2,3)));q=save(tmp_path,Image.new("RGB",size,(1,2,4)),"b.png")
    r=compare_pixel_changes(p,q,crop=_large_crop(size,[0,0,2000,2000]))
    schema(r)
    assert r["changed_pixels"]==4_000_000 and r["components"]==1
    assert r["regions"]==[{"box_pixels":[0,0,2000,2000],"pixels":4_000_000,"bbox":[0,0,1,1]}]
    loads=[]
    real=ImageFile.ImageFile.load
    def spy(self,*args,**kw):loads.append(self.size);return real(self,*args,**kw)
    monkeypatch.setattr(ImageFile.ImageFile,"load",spy)
    for box in ([0,0,2000,2001],[0,0,4000,2250]):
        r=compare_pixel_changes(p,q,crop=_large_crop(size,box),channel_tolerance=16);schema(r)
        assert r["status"]=="abstain" and r["reason"]=="crop_cap" and r["changed_pixels"] is None
        assert r["first_size"]==r["second_size"]==list(size) and r["channel_tolerance"]==16
        assert "region" not in r and loads==[]
        assert "Choose a smaller region" in pixel_changes.render_pixel_changes(r)
    with monkeypatch.context() as m:
        m.setattr(color_regions,"_crop_box",lambda *a:[0,0,4001,1])
        with pytest.raises(ValueError,match="outside native source bounds"):
            compare_pixel_changes(p,q,crop=[0,0,.5,.5])
        assert loads==[]


def _header_only_png(path,size,depth=8,color_type=2):
    def chunk(tag,data):
        return struct.pack(">I",len(data))+tag+data+struct.pack(">I",zlib.crc32(tag+data)&0xffffffff)
    w,h=size
    path.write_bytes(b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">2I5B",w,h,depth,color_type,0,0,0))+
                     chunk(b"IDAT",zlib.compress(b"\0"))+chunk(b"IEND",b""))
    return path


def test_large_native_crop_preflight_source_boundaries(tmp_path,monkeypatch):
    from PIL import ImageFile
    from blindsight import measure_color_regions
    size=(4000,2250);crop=_large_crop(size,[0,0,1,1])
    p=save(tmp_path,Image.new("RGB",size,"white"))
    over=_header_only_png(tmp_path/"over.png",(4000,2251))
    side=_header_only_png(tmp_path/"side.png",(4097,10))
    depth=_header_only_png(tmp_path/"depth.png",size,16,2)
    gray=_header_only_png(tmp_path/"gray16.png",size,16,0)
    different=save(tmp_path,Image.new("RGB",(4000,2249),"white"),"different.png")
    small=save(tmp_path,Image.new("RGB",(4,4),"white"),"small.png")
    webp=save(tmp_path,Image.new("RGB",size,"white"),"large.webp",lossless=True)
    gif=save(tmp_path,Image.new("P",size,1),"large.gif")
    anim=save(tmp_path,Image.new("RGB",size,"white"),"anim.png",save_all=True,
              append_images=[Image.new("RGB",size,"black")],duration=100)
    too_big=tmp_path/"bytes.png"
    with too_big.open("wb") as f:
        f.write(b"not png");f.seek(32*1024*1024);f.write(b"\0")
    loads=[];real=ImageFile.ImageFile.load
    def spy(self,*args,**kw):loads.append(self.size);return real(self,*args,**kw)
    monkeypatch.setattr(ImageFile.ImageFile,"load",spy)
    for first,second,expected,source,mode in (
        (small,over,"input_cap","second","rgb8"),(p,over,"input_cap","first","rgb8"),(side,p,"input_cap","first","rgb8"),
        (p,depth,"unsupported_sample_depth","second","rgb8"),(gray,gray,"input_cap","first","gray16"),
        (p,webp,"input_cap","first","rgb8"),(gif,p,"input_cap","first","rgb8"),
        (p,anim,"animated_image","second","rgb8"),(too_big,p,"source_bytes_cap","first","rgb8"),
        (p,different,"input_cap","first","rgb8")):
        r=compare_pixel_changes(first,second,crop=crop,sample_mode=mode);schema(r)
        assert r["reason"]==expected and r.get("reason_source")==source and r["status"]=="abstain"
        assert r["changed_pixels"] is None and loads==[]
    assert measure_color_regions(p,"#ffffff")["reason"]=="input_cap" and loads==[]
    monkeypatch.setattr(Image,"MAX_IMAGE_PIXELS",8_999_999)
    with pytest.warns(Image.DecompressionBombWarning),pytest.raises(ValueError,match="exceeds 8999999 pixels"):
        compare_pixel_changes(p,p,crop=crop)
    assert loads==[]


@pytest.mark.parametrize("mode",["RGBA","LA","L","P"])
def test_large_crop_whole_source_alpha_key_outside_roi_is_not_ignored(tmp_path,mode):
    size=(2001,2000);box=[100,100,103,103];kwargs={}
    if mode=="RGBA":
        a=Image.new(mode,size,(10,20,30,255));bad=(10,20,30,254)
    elif mode=="LA":
        a=Image.new(mode,size,(10,255));bad=(10,254)
    elif mode=="L":
        a=Image.new(mode,size,10);kwargs={"transparency":0};bad=0
    else:
        a=Image.new(mode,size,1);a.putpalette([0,0,0,10,20,30]+[0]*762)
        kwargs={"transparency":0};bad=0
    p=save(tmp_path,a,**kwargs);b=a.copy();b.putpixel((0,0),bad);q=save(tmp_path,b,"b.png",**kwargs)
    crop=_large_crop(size,box)
    positive=compare_pixel_changes(p,p,crop=crop);schema(positive)
    assert positive["changed_pixels"]==0 and positive["image_size"]==[3,3]
    for first,second,source in ((p,q,"second"),(q,p,"first")):
        r=compare_pixel_changes(first,second,crop=crop,channel_tolerance=16);schema(r)
        assert r["status"]=="abstain" and r["reason"]=="nonopaque_image" and r["reason_source"]==source
        assert r["changed_pixels"] is None and r["channel_tolerance"]==16


def test_large_crop_native_orientation_and_sequential_release(tmp_path,monkeypatch):
    size=(2001,2000);crop=_large_crop(size,[100,100,103,103])
    a=Image.new("RGB",size,(10,20,30));exif=Image.Exif();exif[274]=6
    p=save(tmp_path,a,"a.jpg",quality=95);q=save(tmp_path,a,"b.jpg",quality=95,exif=exif)
    images=[];original=pixel_changes._opaque_rgb
    def spy(im,sz,*,box=None):
        assert box==(100,100,103,103)
        if images:
            with pytest.raises(ValueError):images[0].getpixel((0,0))
        images.append(im)
        return original(im,sz,box=box)
    monkeypatch.setattr(pixel_changes,"_opaque_rgb",spy)
    r=compare_pixel_changes(p,q,crop=crop);schema(r)
    assert len(images)==2 and r["changed_pixels"]==0 and r["first_size"]==list(size)
    assert r["exif_applied"] is False


def test_large_crop_cli_mcp_and_invalid_crop_before_paths(tmp_path,capsys,monkeypatch):
    size=(2001,2000);box=[100,100,103,103];crop=_large_crop(size,box)
    p=save(tmp_path,Image.new("RGB",size,"black"));q=save(tmp_path,Image.new("RGB",size,"white"),"b.png")
    expected=compare_pixel_changes(p,q,crop=crop,channel_tolerance=16);schema(expected)
    assert main([str(p),"--compare-pixels-to",str(q),"--crop",*map(str,crop),"--pixel-channel-tolerance","16","-f","json"])==0
    assert json.loads(capsys.readouterr().out)==expected
    r=call({"first":str(p),"second":str(q),"crop":crop,"channel_tolerance":16,"format":"json"})
    assert not r["isError"] and json.loads(r["content"][0]["text"])==expected
    def fail(*args,**kwargs):pytest.fail("invalid crop reached source path")
    monkeypatch.setattr(color_regions,"_native_path",fail)
    with pytest.raises(ValueError,match="between 0 and 1"):
        compare_pixel_changes("missing","missing",crop=[0,0,1.001,1])


@pytest.mark.parametrize("formats",[("png","png"),("png","jpg"),("jpg","png")])
def test_large_pairwise_managed_exit_precedes_core_release(tmp_path,monkeypatch,formats):
    from PIL import JpegImagePlugin, PngImagePlugin
    size=(2001,2000);crop=_large_crop(size,[100,100,103,103]);a=Image.new("RGB",size,"black")
    p=save(tmp_path,a,"first."+formats[0]);q=save(tmp_path,a,"second."+formats[1]);images=[];events=[];indices={}
    for cls in (PngImagePlugin.PngImageFile,JpegImagePlugin.JpegImageFile):
        exit_method,close_method=cls.__exit__,cls.close
        def exited(self,*args,original=exit_method):
            if id(self) in indices:events.append(("exit",indices[id(self)]))
            return original(self,*args)
        def closed(self,*args,original=close_method):
            if id(self) in indices:events.append(("close",indices[id(self)]))
            return original(self,*args)
        monkeypatch.setattr(cls,"__exit__",exited);monkeypatch.setattr(cls,"close",closed)
    old_load=pixel_changes._opaque_rgb;old_measure=color_regions._measure_mask
    def load(im,*args,**kwargs):
        if images:
            with pytest.raises(ValueError):images[0].getpixel((0,0))
        events.append(("decode",len(images)));indices[id(im)]=len(images);images.append(im);return old_load(im,*args,**kwargs)
    def measure(*args,**kwargs):
        for image in images:
            with pytest.raises(ValueError):image.getpixel((0,0))
        events.append(("measure",None));return old_measure(*args,**kwargs)
    monkeypatch.setattr(pixel_changes,"_opaque_rgb",load);monkeypatch.setattr(color_regions,"_measure_mask",measure)
    result=compare_pixel_changes(p,q,crop=crop);schema(result)
    assert result["changed_pixels"]==0
    assert events==[("decode",0),("exit",0),("close",0),("decode",1),("exit",1),("close",1),("measure",None)]


@pytest.mark.parametrize("bad_second",["transparent","truncated"])
def test_large_pairwise_second_failure_keeps_original_reason_and_first_release(tmp_path,monkeypatch,bad_second):
    size=(2001,2000);crop=_large_crop(size,[100,100,103,103]);p=save(tmp_path,Image.new("RGB",size,"black"));q=tmp_path/"bad.png"
    if bad_second=="transparent":
        im=Image.new("RGBA",size,(0,0,0,255));im.putpixel((0,0),(0,0,0,0));im.save(q)
    else:_header_only_png(q,size)
    images=[];old_load=pixel_changes._opaque_rgb
    def load(im,*args,**kwargs):
        if images:
            with pytest.raises(ValueError):images[0].getpixel((0,0))
        images.append(im);return old_load(im,*args,**kwargs)
    monkeypatch.setattr(pixel_changes,"_opaque_rgb",load)
    monkeypatch.setattr(color_regions,"_measure_mask",lambda *a,**k:pytest.fail("failed source reached comparison"))
    if bad_second=="transparent":
        result=compare_pixel_changes(p,q,crop=crop);schema(result)
        assert result["reason"]=="nonopaque_image" and result["reason_source"]=="second"
    else:
        with pytest.raises(OSError):compare_pixel_changes(p,q,crop=crop)
    assert len(images)==2
