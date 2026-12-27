"""Decoder-specific HEIF scope refusal, without a required HEIF dependency."""
from pathlib import Path
from PIL import Image
import pytest

from blindsight import extract
from blindsight.context import load_context
from blindsight.mcp_server import _extract_from_source
from blindsight.image_relation import locate_image
from blindsight.image_changes import compare_images
from blindsight.image_occurrences import find_occurrences
from blindsight.viewport_overlap import measure_viewport_overlap
from blindsight.color_regions import measure_color_regions


@pytest.fixture(params=["HEIF", "HEIC"])
def registered_decoder(request, tmp_path, monkeypatch):
    """Simulate just the third-party plugin's recognized format at the read boundary."""
    source=tmp_path/"camera.heic"
    source.write_bytes(b"decoder-recognized local placeholder")
    other=tmp_path/"proxy.png"
    Image.new("RGB",(220,240),"white").save(other)
    open_image=Image.open
    def patched(path,*args,**kwargs):
        if isinstance(path,(str,Path)) and Path(path)==source:
            image=Image.new("RGB",(220,240),"white")
            image.format=request.param
            # No actual pixel decoding by the fake. A predecode refusal must
            # not attempt to establish coordinates or trust EXIF from it.
            return image
        return open_image(path,*args,**kwargs)
    monkeypatch.setattr(Image,"open",patched)
    return source,other


def test_registered_heif_overview_and_crop_refuse(registered_decoder):
    source,_=registered_decoder
    message="direct HEIF/HEIC"
    with pytest.raises(ValueError,match=message):
        extract(str(source),modules=["stats"])
    with pytest.raises(ValueError,match=message):
        _extract_from_source(str(source),modules=["stats"],crop=(.1,.1,.9,.9))
    # Existing explicit display, ICC and later frame selection stay unsupported.
    with pytest.raises(ValueError):
        extract(str(source),modules=["stats"],coordinate_frame="display")
    with pytest.raises(ValueError):
        extract(str(source),modules=["stats"],color_mode="icc-srgb")
    with pytest.raises(ValueError):
        extract(str(source),modules=["stats"],frame_index=1)


@pytest.mark.parametrize("operation",[locate_image,compare_images,find_occurrences,measure_viewport_overlap])
@pytest.mark.parametrize("reverse",[False,True])
def test_registered_heif_pairwise_refuses_before_claiming_encoded_frame(registered_decoder,operation,reverse):
    source,other=registered_decoder
    paths=(other,source) if reverse else (source,other)
    with pytest.raises(ValueError,match="direct HEIF/HEIC"):
        operation(*map(str,paths))


def test_registered_heif_color_query_existing_unsupported_format(registered_decoder):
    source,_=registered_decoder
    result=measure_color_regions(str(source),"#ffffff",tolerance=0,min_pixels=1)
    assert result["status"]=="abstain" and result["reason"]=="unsupported_format"


def test_jpeg_with_heic_extension_is_not_refused_by_name(tmp_path):
    source=tmp_path/"actually-jpeg.heic"
    Image.new("RGB",(12,12),"blue").save(source,format="JPEG")
    assert extract(str(source),modules=["stats"]).get("stats").available
    assert _extract_from_source(str(source),modules=["stats"],crop=(0,0,1,1)).get("stats").available
