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
from .image_occurrences import find_occurrences
from .viewport_overlap import measure_viewport_overlap

__all__ = ["extract", "locate_image", "compare_images", "find_occurrences", "measure_viewport_overlap", "ImageDescriptor", "ModuleResult"]
__version__ = "0.22.0"
