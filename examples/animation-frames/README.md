# Inspect a later animation frame

This generated status animation has a QR code only on decoder frame 2.

```bash
blindsight examples/animation-frames/status.gif -m codes -f json
blindsight examples/animation-frames/status.gif --frame-index 2 -m codes -f json
```

The first command returns zero decoded codes. The second returns `{"type":"QR","value":"FRAME-ONLY-2468"}`; the source-frame notice records decoder index 2, not the entire animation. Both OpenCV and optional ZXing verified that exact result.

![The actual independently decoded frame 2, with a visible QR code](frame-2.png)

Use the same frame index when inspecting a region of an animated source. Later-frame selection supports GIF, WebP and a strict noninterlaced 8-bit APNG subset. APNG decoder index zero may be a separate fallback image. See [the frame contract](../../docs/reference/reading-images.md#animated-raster-frames).

## APNG fallback versus animation

The generated APNG has a blue fallback image, a partially transparent red rectangle in animation frame zero, and a green rectangle in animation frame one. The fallback is not carried into the animation canvas.

```sh
blindsight examples/animation-frames/poster-apng.png -m colors -f json
blindsight examples/animation-frames/poster-apng.png --frame-index 1 -m colors -f json
blindsight examples/animation-frames/poster-apng.png --frame-index 2 -m colors -f json
```

Decoder indices 1 and 2 report animation indices 0 and 1. Pixels are measured on the usual white background; disposal clears the first rectangle before the second frame. The fallback and these later frames were checked against literal source pixels and Chrome WebCodecs. Partial-alpha OVER onto nontransparent pixels refuses the selected prefix rather than inventing a composite.

For a decoder-supported AVIF sequence, use the same zero-based selector, for example `blindsight tests/fixtures/avif/colors-animated-8bpc.avif --frame-index 1 -m stats` from the checkout root. This measures the selected native decoded raster (blue in this control), not viewer/track display coordinates, HDR or the original bit depth. The reported delay/count come from the decoder; unavailable or corrupt selected frames fail. See [verified examples and limits](../../benchmark/avif-later-selection/README.md).
