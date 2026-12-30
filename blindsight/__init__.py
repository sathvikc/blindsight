"""Blindsight — classical image-to-text descriptor for LLM consumption.

Public API:

    from blindsight import extract
    descriptor = extract("photo.jpg")
    print(descriptor.to_text())
    print(descriptor.to_json())
"""

from .context import DisplayCoordinateError
from .descriptor import ImageDescriptor, ModuleResult
from .extractor import extract
from .image_relation import locate_image
from .image_changes import compare_images
from .pixel_changes import compare_pixel_changes
from .image_occurrences import find_occurrences
from .viewport_overlap import measure_viewport_overlap
from .color_regions import measure_color_regions, measure_color_regions_batch
from .color_runs import measure_color_runs
from .color_connectivity import measure_color_connectivity
from .color_palette import measure_color_palette
from .region_mapping import map_region
from .region_retention import measure_region_retention
from .text_locations import locate_text, locate_text_batch

__all__ = ["extract", "locate_text", "locate_text_batch", "locate_image", "compare_images", "compare_pixel_changes", "find_occurrences", "measure_viewport_overlap", "measure_color_regions", "measure_color_regions_batch", "measure_color_runs", "measure_color_connectivity", "measure_color_palette", "map_region", "measure_region_retention", "ImageDescriptor", "ModuleResult", "DisplayCoordinateError"]
__version__ = "0.47.0"
