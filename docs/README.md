# Blindsight documentation

Blindsight gives a caller measured image evidence without sending the image to a hosted model. Choose the modules that answer your question; use text for a compact descriptor and JSON when you need exact fields or coordinates.

## Start here

- [Installation](guides/installation.md): install for Python, CLI or MCP.
- [Python and command line](guides/usage.md): select modules, read output, set a text budget.
- [MCP](guides/mcp.md): configure the server, request a crop and inspect its result.
- [Exact measurements](guides/exact-measurements.md): choose a color, count scanline pixels, inspect seed groups, locate text and compare screenshots.
- [Share only the evidence your model needs](guides/model-handoff.md): choose fields, understand metadata and source labels.

## Examples

- [Select a specific TIFF page](reference/tiff-pages.md): inspect a page of a multi-page scan without exporting the whole file.

- [Trace arrows inside nested frames](../examples/scoped-diagram/README.md): observe how a cut changes a measured path.
- [Follow box connections, measure containment and query a local graph](reference/geometry.md): runnable Python, CLI and MCP examples.
- [Locate a transformed crop inside a reference](reference/image-location.md): explicit two-image comparison with measured geometry.
- [Measure vertical viewport overlap](reference/viewport-overlap.md): signed raster displacement between two screenshots.
- [Find repeated local raster patches](reference/image-occurrences.md): same-scale appearance evidence or opt-in literal decoded RGB8 window counts.
- [Map a previously measured region](reference/region-mapping.md): compose location, comparison and crop coordinates without image decoding.
- [Measure required-region retention](reference/region-retention.md): estimated full, partial, outside or indeterminate master-to-derivative coverage.
- [Compare visible local changes](reference/image-changes.md): independent residual comparison of two local images.
- [Measure a photographed page outline](reference/page-outline.md): four estimated boundary corners and a perspective preview.
- [Measure outlined interior marks](reference/control-marks.md): repeated squares and circles with local ink evidence.
- [Experimental indexed color grid](reference/indexed-color.md): compact spatial color approximation, explicit opt-in.
- [Discover actual decoded RGB colors and exact counts](reference/color-palette.md).
- [Measure color intervals along selected rows or columns](reference/color-runs.md).
- [Check whether selected color pixels belong to the same connected set](reference/color-connectivity.md).
- [Locate known text without returning unrelated OCR text](reference/text-locations.md).
- [Codes, word positions and photos](reference/reading-images.md): choose the right evidence.
- [Image-to-data showcase](../examples/SHOWCASE.md#image-to-measured-data): actual measured examples and historical descriptor snapshots; not a universal accuracy claim.

## Reference

- [Modules](reference/modules.md): which modules are available and what each reports.
- [Plugins](reference/plugins.md): explicit opt-in for trusted third-party code.
- [Benchmarks](reference/benchmarks.md): results and limitations, with reproducible methods.
- [Design principles](design/PRINCIPLES.md) and [architecture](ARCHITECTURE.md): developer reference.
- [Changelog](../CHANGELOG.md) and [release checklist](guides/release-checklist.md).

If an answer depends on perception or an exact fact that the extractor did not measure, inspect the source image instead. A result being unavailable, omitted or empty is not proof that something does not exist.
