"""Explicit decoded AVIF indices, no browser display or precision claim."""
from pathlib import Path
import pytest
from PIL import Image, features
from blindsight import extract
from blindsight.context import load_context
from blindsight.mcp_server import _extract_from_source

pytestmark = pytest.mark.skipif("avif" not in features.get_supported(), reason="Pillow AVIF decoder unavailable")
FIXTURES = Path(__file__).parent / "fixtures" / "avif"
@pytest.mark.parametrize("name", ["colors-animated-8bpc.avif", "colors-animated-8bpc-alpha-exif-xmp.avif", "colors-animated-12bpc-keyframes-0-2-3.avif"])
@pytest.mark.parametrize("index", [1,2,3,4])
def test_selected_avif_matches_loaded_frame(name,index):
    source=FIXTURES/name
    with Image.open(source) as im:
        for i in range(index+1):
            im.seek(i)
            im.load()
        raw=im.copy()
        duration=im.info["duration"]
        mode=im.mode
        matte=Image.new("RGB",im.size,"white")
        if mode=="RGBA":
            matte.paste(im,mask=im.getchannel("A"))
        else:
            matte=im.convert("RGB")
    ctx=load_context(str(source),frame_index=index,composite_alpha=True)
    assert ctx.pil.size==raw.size and ctx.pil.mode==mode
    assert ctx.pil.tobytes()==raw.tobytes()
    assert ctx.visual_pil.tobytes()==matte.tobytes()
    desc=extract(str(source),frame_index=index,modules=["stats","colors"])
    scope=desc.to_json()["source_frame"]
    assert scope["decoder_frame_index"]==scope["animation_frame_index"]==index
    assert scope["decoder_frame_count"]==5 and scope["duration_ms"]==duration
    assert scope["loop_field"] is None and scope["loop_field_kind"]=="unavailable"
    assert f"AVIF decoder index {index} (animation frame {index})" in desc.to_text()
    crop=_extract_from_source(str(source),frame_index=index,modules=["stats"],crop=(0,.25,.5,.75)).to_json()
    assert crop["source_frame"]==scope
    assert crop["region"]["original_width"]==raw.width and crop["region"]["original_height"]==raw.height

def test_avif_selection_keeps_existing_caps_and_other_views(tmp_path):
    source=FIXTURES/"colors-animated-8bpc.avif"
    with pytest.raises(ValueError,match="source exceeds"):
        large=tmp_path/"large.avif";large.write_bytes(source.read_bytes())
        with large.open("ab") as f:f.truncate(16*1024*1024+1)
        extract(str(large),frame_index=1,modules=["stats"])
    with pytest.raises(ValueError,match="display"):
        extract(str(source),frame_index=1,coordinate_frame="display",modules=["stats"])
    with pytest.raises(ValueError,match="ICC|icc"):
        extract(str(source),frame_index=1,color_mode="icc-srgb",modules=["stats"])
    with pytest.raises(ValueError,match="pairwise loading"):
        load_context(str(source),frame_index=1,composite_alpha=False)
    with pytest.raises(ValueError,match="frame_index"):
        extract(str(source),frame_index=32,modules=["stats"])
