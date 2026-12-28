"""Host behavior for the small, asymmetric RGB TIFFs in our orientation tests."""
import numpy as np
from PIL import Image
import pytest

from blindsight import extract
from blindsight.mcp_server import _extract_from_source


@pytest.fixture
def retained_tiff_tag():
    """Check real decoder pixels first. A retained tag cannot establish the frame."""
    def check(path, code, expected):
        if path.suffix != ".tiff" or code not in range(2, 9):
            return False
        with Image.open(path) as decoded:
            assert decoded.tag_v2[274] == code
            decoded.load()
            np.testing.assert_array_equal(np.asarray(decoded.convert("RGB")), expected)
            post_load = decoded.getexif().get(274)
        if post_load in (None, 1):
            return False
        assert post_load == code
        reason = "^cannot verify decoder-applied TIFF orientation coordinate frame$"
        for frame in ("native", "display"):
            with pytest.raises(ValueError, match=reason):
                extract(str(path), modules=["stats"], coordinate_frame=frame)
            with pytest.raises(ValueError, match=reason):
                _extract_from_source(str(path), modules=["colors"], crop=(.1,.2,.6,.8),
                                     coordinate_frame=frame)
        return True
    return check
