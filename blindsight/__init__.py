"""Blindsight — classical image-to-text descriptor for LLM consumption.

Public API:

    from blindsight import extract
    descriptor = extract("photo.jpg")
    print(descriptor.to_text())
    print(descriptor.to_json())
"""

from .descriptor import ImageDescriptor, ModuleResult
from .extractor import extract
from .image_relation import locate_image
from .image_changes import compare_images

__all__ = ["extract", "locate_image", "compare_images", "ImageDescriptor", "ModuleResult"]
__version__ = "0.14.1"
