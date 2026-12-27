"""The text-only OCR view must disclose the same white matte as extraction."""

import pytest
from PIL import Image, ImageCms, ImageDraw
from blindsight import extract, mcp_server
from blindsight.formatter import alpha_notice


def call(source, **options):
    req = {"jsonrpc":"2.0","id":1,"method":"tools/call",
           "params":{"name":"read_text","arguments":{"source":str(source),**options}}}
    response = mcp_server.handle_message(req, protocol_version="2025-06-18")["result"]
    assert not response["isError"], response
    assert "structuredContent" not in response
    return response["content"][0]["text"]


@pytest.mark.parametrize("kind", ["rgba", "zero", "partial", "la", "keyed", "opaque", "rgb", "oriented"])
def test_native_read_text_discloses_white_matte_exactly_once(tmp_path, monkeypatch, kind):
    path=tmp_path/"alpha.png"
    im=Image.new("RGBA",(80,50),(80,40,20,0))
    ImageDraw.Draw(im).rectangle((10,10,30,30),fill=(0,0,0,255))
    if kind=="zero":
        im=Image.new("RGBA",im.size,(80,40,20,0))
    elif kind=="partial":
        im=Image.new("RGBA",im.size,(80,40,20,128))
    elif kind=="la":
        im=im.convert("LA")
    elif kind=="keyed":
        im=Image.new("P",im.size,0);im.putpalette([255,255,255,0,0,0]+[0]*762)
        im.paste(1,(10,10,30,30));im.info["transparency"]=0
    elif kind=="opaque":
        im=Image.new("RGBA",im.size,(0,0,0,255))
    elif kind=="rgb":
        im=im.convert("RGB")
    if kind=="oriented":
        exif=Image.Exif();exif[274]=6;im.save(path,exif=exif)
    else:im.save(path)
    expected=extract(path,modules=["stats"])
    # Test the notice even when the optional OCR backend is unavailable.
    from blindsight.modules import ocr
    from blindsight.context import ModuleUnavailable
    def unavailable(_):
        raise ModuleUnavailable("test OCR backend unavailable")
    monkeypatch.setattr(ocr,"run",unavailable)
    for strict in (False,True):
        monkeypatch.setattr(mcp_server,"_JSON_ONLY",strict)
        text=call(path)
        assert "OCR unavailable: test OCR backend unavailable" in text
        if expected.image_view:
            assert text.count(alpha_notice(expected.image_view))==1
            if kind=="oriented":assert "source orientation: EXIF 6" in text
        else:assert "transparency composited" not in text


@pytest.mark.parametrize("kind",["page","frame","display","icc"])
def test_existing_selected_scope_notice_not_duplicated(tmp_path,kind):
    im=Image.new("RGBA",(80,50),(40,20,80,128))
    if kind=="page":
        path=tmp_path/"a.tif"
        Image.new("RGBA",im.size,(0,0,0,255)).save(path,save_all=True,append_images=[im])
        opts={"page_index":1}
    elif kind=="frame":
        path=tmp_path/"a.webp"
        Image.new("RGBA",im.size,(0,0,0,0)).save(path,save_all=True,append_images=[im],duration=80,lossless=True)
        opts={"frame_index":1}
    elif kind=="display":
        path=tmp_path/"a.png";exif=Image.Exif();exif[274]=6;im.save(path,exif=exif)
        opts={"coordinate_frame":"display"}
    else:
        path=tmp_path/"a.png";im.save(path,icc_profile=ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes())
        opts={"color_mode":"icc-srgb"}
    result=extract(path,modules=["stats"],**opts)
    text=call(path,**opts)
    assert text.count(alpha_notice(result.image_view))==1
